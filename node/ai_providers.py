"""
node/ai_providers.py — the three AI providers a BYOK bot (node/bot.py) can talk to.

BYOK = the USER's own key (decision 2026-09-28: no operator-paid usage; 2026-10-16: the user
picks the provider, one key per provider for all bots). The key arrives inside the user's E2E
message with every request and is used for that one call only — never stored, never logged.
Exceptions raised here never carry the key either: it travels in headers, not URLs, and errors
are reduced to the codes below before they leave this module.

Error codes (the app shows them localized — keep in sync with AppStore.swift):
  invalid_key           provider rejected the key (401/403)
  no_credit             key is valid but the account has no money/quota left
  rate_limited          provider-side rate limit, try again later
  provider_unavailable  network error, timeout or provider 5xx
  no_model              key works but no usable chat model was found for it
  failed                anything else
"""

import asyncio
import base64
import logging
import re
from typing import List, Optional, Tuple

import httpx

log = logging.getLogger("nevod.ai")

ANTHROPIC = "anthropic"
OPENAI = "openai"
GEMINI = "gemini"
PROVIDERS = (ANTHROPIC, OPENAI, GEMINI)

# Preferred model per provider; if the provider's model list doesn't contain it, pick_model()
# falls back to the newest model of the same family, so a renamed/retired id doesn't break bots.
DEFAULT_MODELS = {
    ANTHROPIC: "claude-sonnet-5-5",
    OPENAI: "chat-latest",
    GEMINI: "gemini-flash-latest",
}

# Thinking and the answer share this limit on all three providers (Claude Sonnet 5.5 thinks on
# its own when `thinking` is omitted; OpenAI reasoning and Gemini thinking count too). 1024 ran
# out on thinking for a legal question: stop=max_tokens, only a thinking block, the user got "…"
# (bot log 2026-11-27). User decision 2026-11-27: 8000 by default, the user can choose another
# in the app (ai-tokens: line, NevdBot). The prompt still asks for short answers.
MAX_TOKENS = 8000
# stop / finish reasons meaning "the token limit ran out" (Anthropic, OpenAI, Gemini)
_LIMIT_STOPS = ("max_tokens", "length", "MAX_TOKENS")
_ANTHROPIC_URL = "https://api.anthropic.com/v1"
_OPENAI_URL = "https://api.openai.com/v1"
_GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"


class AIError(Exception):
    def __init__(self, code: str, overloaded: bool = False):
        super().__init__(code)
        self.code = code
        # The provider is busy right now (HTTP 503 "high demand" / 529 "overloaded") — worth
        # repeating after a pause (NevdBot._waited). 2026-11-23: free Gemini key, 503 at once.
        self.overloaded = overloaded


def _is_overloaded(resp: httpx.Response) -> bool:
    return resp.status_code in (503, 529)


def _headers(provider: str, key: str) -> dict:
    if provider == ANTHROPIC:
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if provider == OPENAI:
        return {"Authorization": f"Bearer {key}"}
    return {"x-goog-api-key": key}


def _log_failure(resp: httpx.Response):
    """What the provider said, for the bot's log: HTTP status and the provider's own error
    status/message (Google/OpenAI/Anthropic put it in error.message). The key travels in
    headers and never appears here; the message is cut short."""
    detail = ""
    try:
        err = (resp.json() or {}).get("error") or {}
        if isinstance(err, dict):
            detail = f"{err.get('status') or err.get('type') or ''} {err.get('message') or ''}".strip()
    except Exception:
        detail = (resp.text or "")[:200]
    log.warning("ai: %s %s -> HTTP %d %s", resp.request.method if resp.request else "?",
                resp.url.path if resp.url else "?", resp.status_code, detail[:300])


def _error_code(resp: httpx.Response) -> str:
    _log_failure(resp)
    status = resp.status_code
    try:
        body = resp.text.lower()
    except Exception:
        body = ""
    if status in (401, 403):
        # Gemini answers an invalid key with 400 API_KEY_INVALID, handled below; a 403 there
        # can also mean "API not enabled for this project" — still a key/account problem.
        return "invalid_key"
    if "credit balance" in body or "insufficient_quota" in body or "billing" in body or status == 402:
        return "no_credit"
    if status == 400 and ("api_key_invalid" in body or "api key not valid" in body):
        return "invalid_key"
    if status == 429:
        return "rate_limited"
    if status >= 500:
        return "provider_unavailable"
    return "failed"


def _key_is_well_formed(key: str) -> bool:
    """Every provider's key is printable ASCII without spaces. Anything else (a stray Cyrillic
    letter or a smart quote from a paste) can't even go into an HTTP header — httpx raises
    UnicodeEncodeError, which once escaped up to the bot's receive loop and silenced it."""
    return bool(key) and key.isascii() and key.isprintable() and not any(c.isspace() for c in key)


async def _request(http: httpx.AsyncClient, method: str, url: str, provider: str, key: str,
                   json: Optional[dict] = None) -> dict:
    if not _key_is_well_formed(key):
        raise AIError("invalid_key")
    try:
        resp = await http.request(method, url, headers=_headers(provider, key), json=json)
    except httpx.HTTPError as e:
        log.warning("ai: %s %s -> network error %s", method, httpx.URL(url).path, type(e).__name__)
        # A dropped connection is worth another try within the user's wait, like a 503.
        raise AIError("provider_unavailable", overloaded=True) from None
    if resp.status_code >= 400:
        raise AIError(_error_code(resp), overloaded=_is_overloaded(resp))
    try:
        return resp.json()
    except ValueError:
        raise AIError("failed") from None


async def list_models(http: httpx.AsyncClient, provider: str, key: str) -> List[str]:
    """The free "is this key good" call (decision 2026-09-28) — also tells us which models exist."""
    if provider == ANTHROPIC:
        data = await _request(http, "GET", f"{_ANTHROPIC_URL}/models?limit=100", provider, key)
        return [m.get("id", "") for m in data.get("data", [])]
    if provider == OPENAI:
        data = await _request(http, "GET", f"{_OPENAI_URL}/models", provider, key)
        return [m.get("id", "") for m in data.get("data", [])]
    if provider == GEMINI:
        data = await _request(http, "GET", f"{_GEMINI_URL}/models?pageSize=1000", provider, key)
        return [m.get("name", "").removeprefix("models/") for m in data.get("models", [])
                if "generateContent" in m.get("supportedGenerationMethods", ["generateContent"])]
    raise AIError("failed")


# Matched against whole name parts ("gpt-5.6-mini" → mini), not substrings — "gemini" contains "mini".
_EXCLUDE = re.compile(r"(?:^|[-.])(mini|nano|lite|audio|realtime|image|tts|transcribe|search|embed\w*|"
                      r"vision|live|preview|exp|instruct|haiku|opus|codex|moderation|dall|whisper)"
                      r"(?=$|[-.\d])")


_DATE = re.compile(r"-?(\d{4})-?(\d{2})-?(\d{2})$")


def _version_key(model_id: str) -> Tuple:
    """Version numbers first, snapshot date only as a tie-breaker — otherwise
    "gpt-5-2025-08-07" would outrank "gpt-5.6" on the date's digits."""
    m = _DATE.search(model_id)
    base = model_id[:m.start()] if m else model_id
    date = int("".join(m.groups())) if m else 99999999   # undated alias = newest of its version
    return tuple(int(n) for n in re.findall(r"\d+", base)), date


def pick_model(provider: str, available: List[str], preferred: Optional[str] = None) -> Optional[str]:
    want = preferred or DEFAULT_MODELS[provider]
    if want in available:
        return want
    family = {ANTHROPIC: r"^claude-sonnet", OPENAI: r"^gpt-", GEMINI: r"^gemini-.*flash"}[provider]
    candidates = [m for m in available if re.search(family, m) and not _EXCLUDE.search(m)]
    if not candidates:
        return None
    return max(candidates, key=_version_key)


# A lighter model of the same provider, tried once when the main one stays overloaded (user
# decision 2026-11-23, option 2). Gemini only: Flash-Lite.
LITE_MODELS = {GEMINI: "gemini-flash-lite-latest"}


def pick_lite_model(provider: str, available: List[str]) -> Optional[str]:
    want = LITE_MODELS.get(provider)
    if not want:
        return None
    if want in available:
        return want
    candidates = [m for m in available if re.search(r"^gemini-.*flash-lite", m)
                  and not re.search(r"(?:^|[-.])(preview|exp|audio|image|tts|live)(?=$|[-.\d])", m)]
    return max(candidates, key=_version_key) if candidates else None


async def lite_model(http: httpx.AsyncClient, provider: str, key: str) -> Optional[str]:
    if provider not in LITE_MODELS:
        return None
    return pick_lite_model(provider, await list_models(http, provider, key))


async def check_key(http: httpx.AsyncClient, provider: str, key: str,
                    preferred: Optional[str] = None) -> str:
    """Returns the model to use with this key, or raises AIError."""
    model = pick_model(provider, await list_models(http, provider, key), preferred)
    if not model:
        raise AIError("no_model")
    return model


# ─── photos, voice messages, videos (WORK_PLAN 27, user decisions 2026-11-22) ───
#   image — all three providers; audio — Gemini directly, OpenAI via speech-to-text, not Claude;
#   video — Gemini only. Anything else: the bot says the provider can't (unsupported_audio /
#   unsupported_video / unsupported_file), it doesn't cut video into frames on the node.
IMAGE, AUDIO, VIDEO = "image", "audio", "video"
_GEMINI_UPLOAD_URL = "https://generativelanguage.googleapis.com/upload/v1beta/files"
_OPENAI_TRANSCRIBE_MODEL = "whisper-1"
_VIDEO_READY_TIMEOUT = 180.0


def media_kind(mime: str) -> Optional[str]:
    m = (mime or "").lower()
    for kind in (IMAGE, AUDIO, VIDEO):
        if m.startswith(kind + "/"):
            return kind
    return None


def supports(provider: str, kind: str) -> bool:
    if kind == IMAGE:
        return provider in PROVIDERS
    if kind == AUDIO:
        return provider in (OPENAI, GEMINI)
    if kind == VIDEO:
        return provider == GEMINI
    return False


def _wire_mime(mime: str, kind: str) -> str:
    """The app records voice as AAC in an MP4 container (.m4a) and sends video as MP4."""
    m = (mime or "").lower()
    if kind == AUDIO and m in ("audio/m4a", "audio/x-m4a", "audio/aac", "audio/mp4"):
        return "audio/mp4"
    return m


async def transcribe(http: httpx.AsyncClient, key: str, data: bytes, filename: str) -> str:
    """OpenAI speech-to-text (multipart), for voice messages to an OpenAI-keyed bot."""
    if not _key_is_well_formed(key):
        raise AIError("invalid_key")
    try:
        resp = await http.post(f"{_OPENAI_URL}/audio/transcriptions", headers=_headers(OPENAI, key),
                               data={"model": _OPENAI_TRANSCRIBE_MODEL},
                               files={"file": (filename, data, "audio/mp4")})
    except httpx.HTTPError as e:
        log.warning("ai: POST /v1/audio/transcriptions -> network error %s", type(e).__name__)
        raise AIError("provider_unavailable") from None
    if resp.status_code >= 400:
        raise AIError(_error_code(resp))
    try:
        return (resp.json().get("text") or "").strip()
    except ValueError:
        raise AIError("failed") from None


async def _gemini_upload(http: httpx.AsyncClient, key: str, data: bytes, mime: str) -> dict:
    """Gemini Files API (resumable upload) — a video is too big for an inline request. Returns
    the file record once Gemini has processed it (state ACTIVE)."""
    if not _key_is_well_formed(key):
        raise AIError("invalid_key")
    h = _headers(GEMINI, key)
    try:
        start = await http.post(_GEMINI_UPLOAD_URL, headers={
            **h, "X-Goog-Upload-Protocol": "resumable", "X-Goog-Upload-Command": "start",
            "X-Goog-Upload-Header-Content-Length": str(len(data)),
            "X-Goog-Upload-Header-Content-Type": mime}, json={"file": {"display_name": "nevod-video"}})
        if start.status_code >= 400:
            raise AIError(_error_code(start))
        url = start.headers.get("x-goog-upload-url")
        if not url:
            raise AIError("failed")
        up = await http.post(url, headers={**h, "X-Goog-Upload-Offset": "0",
                                           "X-Goog-Upload-Command": "upload, finalize"},
                             content=data, timeout=300.0)
        if up.status_code >= 400:
            raise AIError(_error_code(up))
        f = (up.json() or {}).get("file") or {}
        name = f.get("name")
        if not name:
            raise AIError("failed")
        loop = asyncio.get_running_loop()
        deadline = loop.time() + _VIDEO_READY_TIMEOUT
        while f.get("state") == "PROCESSING":
            if loop.time() > deadline:
                await _gemini_delete(http, key, name)
                raise AIError("provider_unavailable")
            await asyncio.sleep(3)
            g = await http.get(f"{_GEMINI_URL}/{name}", headers=h)
            if g.status_code >= 400:
                raise AIError(_error_code(g))
            f = g.json() or {}
        if f.get("state") != "ACTIVE":
            await _gemini_delete(http, key, name)
            raise AIError("failed")
        return f
    except httpx.HTTPError as e:
        log.warning("ai: gemini file upload -> network error %s", type(e).__name__)
        raise AIError("provider_unavailable") from None
    except ValueError:
        raise AIError("failed") from None


async def _gemini_delete(http: httpx.AsyncClient, key: str, name: str):
    try:
        await http.delete(f"{_GEMINI_URL}/{name}", headers=_headers(GEMINI, key))
    except httpx.HTTPError:
        pass


def image_turn(provider: str, mime: str, data: bytes, text: str) -> dict:
    """A user turn with a photo, in the provider's own shape — also used to put the last photo
    back into the history for follow-up questions (node/bot.py, WORK_PLAN 28)."""
    b64 = base64.b64encode(data).decode("ascii")
    mime = _wire_mime(mime, IMAGE)
    if provider == ANTHROPIC:
        return {"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": mime, "data": b64}},
            {"type": "text", "text": text}]}
    if provider == OPENAI:
        return {"role": "user", "content": [
            {"type": "text", "text": text},
            {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}]}
    return {"role": "user", "parts": [{"inline_data": {"mime_type": mime, "data": b64}}, {"text": text}]}


async def chat_media(http: httpx.AsyncClient, provider: str, key: str, model: str, system: str,
                     history: List[dict], kind: str, mime: str, data: bytes, prompt: str,
                     max_tokens: int = MAX_TOKENS) -> str:
    """One turn with an attachment: `history` (text only) + a user turn = the file + `prompt`.
    The file is sent for this call only; a Gemini upload is deleted right after the answer."""
    if not supports(provider, kind):
        raise AIError(f"unsupported_{kind}" if kind in (AUDIO, VIDEO) else "unsupported_file")
    mime = _wire_mime(mime, kind)
    if kind == IMAGE:
        return await chat(http, provider, key, model, system,
                          history + [image_turn(provider, mime, data, prompt)], max_tokens)
    if provider == OPENAI:   # audio: speech-to-text first
        transcript = await transcribe(http, key, data, "voice.m4a")
        turn = {"role": "user", "content": f"{prompt}\n\nTranscript of the voice message:\n{transcript}"}
        return await chat(http, provider, key, model, system, history + [turn], max_tokens)
    # Gemini: audio inline, video through the Files API
    uploaded = None
    if kind == VIDEO:
        uploaded = await _gemini_upload(http, key, data, mime)
        part = {"file_data": {"mime_type": mime, "file_uri": uploaded.get("uri", "")}}
    else:
        part = {"inline_data": {"mime_type": mime, "data": base64.b64encode(data).decode("ascii")}}
    try:
        return await chat(http, provider, key, model, system,
                          history + [{"role": "user", "parts": [part, {"text": prompt}]}], max_tokens)
    finally:
        if uploaded:
            await _gemini_delete(http, key, uploaded["name"])


def _log_empty(provider: str, model: str, stop: Optional[str], category: Optional[str],
               blocks: List[str], out_tokens) -> None:
    """The provider answered without any text — the user sees "…". Why (2026-11-27: AI Assistant
    on Claude answered "…" three times in a row; the log was lost on redeploy). No message text."""
    log.info("ai: %s %s answered without text — stop=%s category=%s blocks=%s output_tokens=%s",
             provider, model, stop, category, blocks, out_tokens)
    if stop in _LIMIT_STOPS:
        # Thinking used up the whole limit: tell the user to raise it instead of "…"
        # (user request 2026-11-27).
        raise AIError("out_of_tokens")


async def chat(http: httpx.AsyncClient, provider: str, key: str, model: str,
               system: str, history: List[dict], max_tokens: int = MAX_TOKENS) -> str:
    """history: [{"role": "user"|"assistant", "content": str}], oldest first. A turn may carry
    provider-shaped content instead (chat_media): a content list (Claude, OpenAI) or "parts"
    (Gemini) — passed through as is."""
    if provider == ANTHROPIC:
        data = await _request(http, "POST", f"{_ANTHROPIC_URL}/messages", provider, key, json={
            "model": model, "max_tokens": max_tokens, "system": system, "messages": history,
        })
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        if not text.strip():
            _log_empty(provider, model, data.get("stop_reason"),
                       (data.get("stop_details") or {}).get("category"),
                       [b.get("type") for b in data.get("content", [])],
                       (data.get("usage") or {}).get("output_tokens"))
    elif provider == OPENAI:
        data = await _request(http, "POST", f"{_OPENAI_URL}/chat/completions", provider, key, json={
            "model": model, "max_completion_tokens": max_tokens,
            "messages": [{"role": "system", "content": system}] + history,
        })
        choices = data.get("choices") or [{}]
        text = (choices[0].get("message") or {}).get("content") or ""
        if not text.strip():
            _log_empty(provider, model, choices[0].get("finish_reason"), None, [],
                       (data.get("usage") or {}).get("completion_tokens"))
    elif provider == GEMINI:
        data = await _request(http, "POST", f"{_GEMINI_URL}/models/{model}:generateContent",
                              provider, key, json={
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "model" if m["role"] == "assistant" else "user",
                          "parts": m.get("parts") or [{"text": m["content"]}]} for m in history],
            "generationConfig": {"maxOutputTokens": max_tokens},
        })
        candidates = data.get("candidates") or [{}]
        parts = (candidates[0].get("content") or {}).get("parts") or []
        text = "".join(p.get("text", "") for p in parts)
        if not text.strip():
            _log_empty(provider, model, candidates[0].get("finishReason"), None, [],
                       (data.get("usageMetadata") or {}).get("candidatesTokenCount"))
    else:
        raise AIError("failed")
    return text.strip() or "…"
