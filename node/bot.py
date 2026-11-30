"""
node/bot.py — generic AI-agent cell connector (Cluster Б: "AI-агент на открытой ноде").

Connects any AI agent to a Nevod node as an ordinary cell — see node/client.py's
CellClient, already built for exactly this ("connects a cell (user or AI
agent) to a Nevod node"). A bot is just another cell talking the normal
protocol, not special node infrastructure; runs as its own process,
independent of node.py.

This file is persona-agnostic: --name/--system-prompt(-file) configure WHICH
agent a given run is. "Tolmach" (a translator) was the first agent built on
this connector — see the default prompt below for its exact wording — but
any other persona (FAQ bot, assistant for a specific community, etc.) is
just a different invocation of the same script, not a fork of it.

Scope, per the agreed design (MD_Discuss/DISCUSS_NODE_ADMISSION.md and Cluster
Б planning): an agent built on this connector ONLY replies with text — no
tool/function-calling access, no remote execution on anyone's device, no
built-in payment/metering ("оплата вне протокола" — if a bot charges, that
happens entirely outside Nevod). BYOK: the bot has no API key of its own —
every request carries the user's own key for the provider THEY chose (Claude,
ChatGPT or Gemini), used for that one call and never stored or logged (user
decisions 2026-09-28 and 2026-10-16; wire format below). An optional --allowed-cells
whitelist restricts who may talk to a given instance at all (default: open
to everyone who finds it).

First-contact reachability turned out to already be solved, just under a
different name than we first assumed: NevdClient.swift's send() already
prepends a "card:cellId@nodeAddr|nodeId|encPubKeyHex\n" line to EVERY
outgoing message (see its `cardLine`/`formatCard`/`parseCard` in
Models.swift) — not just first contact, always. AppStore.swift's incoming
handler already auto-offers to add an unknown sender as a contact from that
same line (`pendingCard`/AddContactBanner). So instead of inventing a new
"pubkey:" prefix (an earlier draft of this file did exactly that — redundant
with something that already existed), this bot reuses the real "card:"
convention: parses it from incoming messages the same way the iOS client
does, and prepends its own in every reply. A human's ContactsView "Add
Contact" screen also accepts a raw card string pasted directly (no QR, no
node round-trip) — so a bot's card, printed at startup, can be pasted
straight in to start a real conversation with it today, without waiting on
the (separately discussed, not yet built) "tap a planet to start chatting"
UI. Reaches only whoever the sender already chose to message — the card line
lives inside the E2E-encrypted payload, same trust boundary as the message
content itself, never visible to routing nodes.
"""

import argparse
import asyncio
import base64
import binascii
import contextlib
import logging
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

import httpx

from . import ai_providers as ai
from .identity import CellIdentity
from .client import CellClient

log = logging.getLogger("nevod.bot")

DEFAULT_NAME = "Nevod Bot"
MAX_HISTORY_MESSAGES = 6  # per-sender, short-term only — not persisted across restarts
TYPING_INTERVAL = 4.0     # seconds between "typing" signals; the app shows one for ~6 s

DEFAULT_SYSTEM_PROMPT = (
    "You are an assistant reachable on the Nevod messaging network. Keep "
    "replies short — this is a chat, not an essay. You have no ability to "
    "run code, browse the web, or take any action outside "
    "this conversation; if asked to do something like that, say plainly "
    "that you can't."
)

# The first agent built on this connector — "Tolmach" (from Russian «толмач»,
# "interpreter"), a translator. Not used unless a run explicitly asks for it
# (--system-prompt-file pointed at a file with this text, or --system-prompt
# passed directly) — kept here only as the canonical example wording.
TOLMACH_SYSTEM_PROMPT = (
    'You are "Tolmach" (from Russian «толмач», "interpreter"), a translation '
    "assistant reachable on the Nevod messaging network. Translate whatever "
    "text the user sends — including the text on a photo and what is said in a "
    "voice message or video — or answer direct questions about a translation. "
    "Keep replies short — this is a chat, not an essay. You have no ability "
    "to run code, browse the web, or take any action outside "
    "this conversation; if asked to do something like that, say plainly "
    "that you can't and that you only translate."
)


# ─── wire-level "card:" prefix — see module docstring; must match
#     Models.swift's formatCard()/parseCard() byte-for-byte ────────────────

_CARD_RE = re.compile(r"^card:([0-9a-f]{64})@([^|]+)\|([^|]+)\|([0-9a-f]{64})\n",
                      re.IGNORECASE)


def wrap_card(cell_id: str, node_addr: str, node_id: str, enc_pubkey: bytes, text: str) -> str:
    return f"card:{cell_id}@{node_addr}|{node_id}|{enc_pubkey.hex()}\n{text}"


def card_string(cell_id: str, node_addr: str, node_id: str, enc_pubkey: bytes) -> str:
    """The bare card (no leading 'card:', no message body) — this is what a
    human pastes into ContactsView's "Add Contact" text field."""
    return f"{cell_id}@{node_addr}|{node_id}|{enc_pubkey.hex()}"


def strip_prefixes(text: str) -> Tuple[Optional[bytes], str]:
    """Mirrors NevdClient.swift's prefix-chain convention (card: outermost,
    then reply:, then slavonic:) — strips whatever's present. Returns the
    sender's embedded enc_pubkey (None if absent) and the underlying text."""
    sender_pubkey = None
    m = _CARD_RE.match(text)
    if m:
        sender_pubkey = bytes.fromhex(m.group(4))
        text = text[m.end():]
    if text.startswith("reply:"):
        nl = text.find("\n")
        if nl != -1:
            text = text[nl + 1:]
    if text.startswith("slavonic:\n"):
        text = text[len("slavonic:\n"):]
    return sender_pubkey, text


# ─── BYOK wire lines (inside the E2E payload, right after the card: line) ───
#     Must match AppStore.swift byte-for-byte. The key never appears in the sender's
#     own stored message — the app adds the line only to what goes on the wire.
#
#   user → bot, ordinary message:  "ai-key:<provider>:<key>\n" + [reply:/slavonic:] + text
#   user → bot, key check (silent): "ai-check:<provider>:<key>"
#   bot → user (silent):            "ai-check-result:<provider>:ok"
#                                   "ai-check-result:<provider>:<error code>"
#                                   "ai-error:<error code>:<provider>"  (no_key: provider empty)
#   Error codes: node/ai_providers.py.

AI_KEY_PREFIX = "ai-key:"
AI_CHECK_PREFIX = "ai-check:"
# Silent control signals the app sends to every chat partner — no answer expected.
_CONTROL_PREFIXES = ("delete:", "edit:", "identity_deleted:", "notify:",
                     # a file fragment (avatar, photo) — a bot takes text only; older apps
                     # sent a file's last fragment as a plain message, and the bot answered
                     # an avatar change with "no key" (2026-11-02)
                     "chunk:")


# ─── files: photos, voice messages, videos (WORK_PLAN 27) ────────────────────
#   The app streams a file as fragments (AppStore.sendChunkedStream):
#     "chunk:<tid>:0/<total>/<slot>\n<tag>:<mime>[;name=…]"   header; to a BYOK bot the app
#                                                             adds "\nai-key:<provider>:<key>"
#     "chunk:<tid>:<i>/<total>/<slot>\n<base64>"              data, i = 1 … total-1
#   Fragments may repeat (resume) or arrive out of order. The file is put together in a
#   temporary file, sent to the provider with the user's key for that one call and deleted —
#   the node keeps nothing. Extra error codes for the app: unsupported_audio,
#   unsupported_video, unsupported_file (the provider can't), too_large.
_CHUNK_RE = re.compile(r"^chunk:([^:\n]{1,100}):(\d+)/(\d+)/(\d+)\n")
MEDIA_MAX_BYTES = {ai.IMAGE: 20 * 1024 * 1024,    # the app sends 1920 px JPEG, ~1 MB
                   ai.AUDIO: 15 * 1024 * 1024,    # a 10-minute voice message is ~5 MB
                   ai.VIDEO: 52 * 1024 * 1024}    # the app's limit is 50 MB
MEDIA_IDLE_SECONDS = 600            # an unfinished file is dropped after 10 min of silence
MAX_PENDING_PER_SENDER = 2
MAX_SLOT = 1024 * 1024

MEDIA_PROMPTS = {
    ai.IMAGE: "[The user sent a photo without a caption. Respond to it according to your "
              "role: a translator translates the text visible on it; otherwise describe what "
              "matters or answer what the user most likely wants.]",
    ai.AUDIO: "[The user sent a voice message. Start your reply with the transcript of what "
              "was said, on its own line, prefixed with the word for \"Recognized:\" in the "
              "language of this conversation (in Russian: «Распознано:»). Then a blank line, "
              "then respond according to your role: a translator gives the translation.]",
    ai.VIDEO: "[The user sent a video. Respond to it according to your role: a translator "
              "translates what is said and the text shown in it; otherwise describe what "
              "matters.]",
}
PHOTO_MEMORY_SECONDS = 600   # the last photo stays for follow-up questions (WORK_PLAN 28)
LANG_NAMES = {"en": "English", "ru": "Russian", "uk": "Ukrainian", "de": "German",
              "tr": "Turkish", "es": "Spanish", "it": "Italian", "fr": "French"}
AI_LANG_PREFIX = "ai-lang:"
_LANG_RE = re.compile(r"^[A-Za-z]{2,3}(?:[-_][A-Za-z0-9]{2,8})?$")


def take_lang_line(text: str) -> Tuple[Optional[str], str]:
    """'ai-lang:<code>\n…' (the app's language, right after the key line) -> (code, rest)."""
    if not text.startswith(AI_LANG_PREFIX):
        return None, text
    line, sep, rest = text[len(AI_LANG_PREFIX):].partition("\n")
    code = line.strip()
    return (code.lower() if _LANG_RE.match(code) else None), (rest if sep else "")


AI_WAIT_PREFIX = "ai-wait:"
DEFAULT_WAIT_SECONDS = 180          # when the app sends no ai-wait: line (builds before 1.4)
WAIT_MIN_SECONDS, WAIT_MAX_SECONDS = 30, 900
RETRY_FIRST_DELAY, RETRY_MAX_DELAY = 3.0, 30.0   # pauses between tries while the provider is overloaded

AI_TOKENS_PREFIX = "ai-tokens:"
TOKENS_MIN, TOKENS_MAX = 1000, 32000


def take_wait_line(text: str) -> Tuple[Optional[int], str]:
    """'ai-wait:<seconds>\n…' (how long the user is ready to wait for the provider's answer,
    chosen in the bot's chat settings; right after the ai-lang: line) -> (seconds, rest)."""
    if not text.startswith(AI_WAIT_PREFIX):
        return None, text
    line, sep, rest = text[len(AI_WAIT_PREFIX):].partition("\n")
    try:
        secs = max(WAIT_MIN_SECONDS, min(WAIT_MAX_SECONDS, int(line.strip())))
    except ValueError:
        secs = None
    return secs, (rest if sep else "")


def take_tokens_line(text: str) -> Tuple[Optional[int], str]:
    """'ai-tokens:<n>\n…' (the answer's token limit — thinking included — chosen in the app's
    AI bot settings; right after the ai-wait: line) -> (n clamped, rest). None: no line /
    builds before it -> ai.MAX_TOKENS (user request 2026-11-27)."""
    if not text.startswith(AI_TOKENS_PREFIX):
        return None, text
    line, sep, rest = text[len(AI_TOKENS_PREFIX):].partition("\n")
    try:
        n = max(TOKENS_MIN, min(TOKENS_MAX, int(line.strip())))
    except ValueError:
        n = None
    return n, (rest if sep else "")


MEDIA_HISTORY_TEXT = {ai.IMAGE: "[photo]", ai.AUDIO: "[voice message]", ai.VIDEO: "[video]"}


class _Assembly:
    def __init__(self, path: str, total: int, slot: int):
        self.path = path
        self.total = total
        self.slot = slot
        self.got: Set[int] = set()
        self.mime: Optional[str] = None
        self.tag: Optional[str] = None
        self.provider: Optional[str] = None
        self.key: Optional[str] = None
        self.size = 0
        self.touched = time.monotonic()

    @property
    def complete(self) -> bool:
        return self.mime is not None and len(self.got) == self.total


def parse_ai_line(text: str, prefix: str) -> Tuple[Optional[str], Optional[str], str]:
    """(provider, key, rest) if `text` starts with `prefix`, else (None, None, text)."""
    if not text.startswith(prefix):
        return None, None, text
    line, sep, rest = text[len(prefix):].partition("\n")
    provider, _, key = line.partition(":")
    return provider.strip(), key.strip(), rest if sep else ""


# ─── bot ─────────────────────────────────────────────────────────────────

class NevdBot:
    def __init__(self, identity: CellIdentity,
                 system_prompt: str = DEFAULT_SYSTEM_PROMPT,
                 providers: Tuple[str, ...] = ai.PROVIDERS,
                 models: Optional[Dict[str, str]] = None,
                 allowed_cells: Optional[Set[str]] = None,
                 http_client: Optional[httpx.AsyncClient] = None):
        self._system_prompt = system_prompt
        self._providers = tuple(providers)
        self._preferred = dict(models or {})
        # Model actually chosen per provider, learned from a successful key check (list
        # models) — shared by all users. Keys themselves are never kept.
        self._models: Dict[str, str] = {}
        # None = open to everyone (default). A non-None set restricts replies
        # to only those cell_ids — anyone else is silently ignored, no reply
        # at all (avoids confirming to a stranger that this bot exists/is
        # reachable, rather than politely declining).
        self._allowed_cells = allowed_cells
        # Read timeout above the longest wait a user can choose (ai-wait:, up to 15 min) — the
        # bot cuts each provider call at the user's wait itself (_waited). Was 60 s: a
        # standalone bot (Tolmach) dropped a slow Gemini answer at 60 s (2026-11-23).
        self._http = http_client or httpx.AsyncClient(http2=True, timeout=httpx.Timeout(960.0, connect=15.0))
        self._owns_http = http_client is None
        self._known_pubkeys: Dict[str, bytes] = {}   # cell_id -> enc_pubkey
        self._history: Dict[str, List[dict]] = {}    # cell_id -> [{"role", "content"}], RAM only
        self._node_addr: str = ""
        self._tasks: Set[asyncio.Task] = set()
        self._sender_locks: Dict[str, asyncio.Lock] = {}
        self._assemblies: Dict[Tuple[str, str], _Assembly] = {}   # (cell_id, tid) -> file in progress
        self._langs: Dict[str, str] = {}   # cell_id -> app language code (ai-lang: line), RAM only
        self._waits: Dict[str, int] = {}   # cell_id -> seconds to wait for the provider (ai-wait: line), RAM only
        self._tokens: Dict[str, int] = {}  # cell_id -> answer token limit (ai-tokens: line), RAM only
        # Transfers seen to be something else (an avatar): later fragments of it are skipped
        # instead of opening a new file each time.
        self._ignored: Dict[Tuple[str, str], float] = {}
        self.client = CellClient(identity, on_message=self._on_message, on_chunk=self._on_message)

    @property
    def card(self) -> str:
        """This bot's own card — paste-ready for ContactsView's "Add Contact"
        screen. Only valid after connect()."""
        return card_string(self.client.cell_id, self._node_addr, self.client.node_id,
                           self.client.identity.encryption.public)

    async def connect(self, address: str, expected_fingerprint: Optional[str] = None, *,
                      scheme: str = "wss", public_address: Optional[str] = None,
                      expected_node_id: Optional[str] = None):
        """public_address: what goes into the bot's card for the app, when the bot itself
        dials another address (a node's in-process bot uses its loopback port)."""
        self._node_addr = public_address or address
        await self.client.connect(address, expected_node_id=expected_node_id,
                                  expected_fingerprint=expected_fingerprint, scheme=scheme)

    async def close(self):
        for t in list(self._tasks):
            t.cancel()
        for a in self._assemblies.values():
            _remove(a.path)
        self._assemblies.clear()
        await self.client.disconnect()
        if self._owns_http:
            await self._http.aclose()

    @contextlib.asynccontextmanager
    async def _typing(self, cell_id: str, node_id: str):
        """While the AI works, the user sees "typing…" (WORK_PLAN 26): a T.TYPING signal at
        once and every TYPING_INTERVAL seconds until the answer is ready."""
        async def beat():
            while True:
                try:
                    await self.client.send_typing(cell_id, node_id, self._known_pubkeys[cell_id])
                except Exception:
                    return
                await asyncio.sleep(TYPING_INTERVAL)
        task = asyncio.create_task(beat())
        try:
            yield
        finally:
            task.cancel()

    async def _reply(self, cell_id: str, node_id: str, text: str, silent: bool = False):
        wrapped = wrap_card(self.client.cell_id, self._node_addr, self.client.node_id,
                            self.client.identity.encryption.public, text)
        await self.client.send(cell_id, node_id, self._known_pubkeys[cell_id],
                               wrapped.encode("utf-8"), silent=silent)

    async def _on_message(self, from_addr: str, plaintext: bytes):
        # Answered in the background: the receive loop awaits this callback, and one slow
        # AI call (seconds) must not hold up everyone else's messages. A per-sender lock
        # keeps one user's turns in order, so their short history stays paired.
        task = asyncio.create_task(self._handle_in_order(from_addr, plaintext))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    async def _handle_in_order(self, from_addr: str, plaintext: bytes):
        lock = self._sender_locks.setdefault(from_addr.partition("@")[0], asyncio.Lock())
        async with lock:
            try:
                await self._handle(from_addr, plaintext)
            except Exception:
                log.exception("bot: failed to handle a message from %s", from_addr[:8])

    async def _handle(self, from_addr: str, plaintext: bytes):
        cell_id, _, node_id = from_addr.partition("@")
        if self._allowed_cells is not None and cell_id not in self._allowed_cells:
            log.info("bot: message from %s ignored (not on allow-list)", cell_id[:8])
            return
        try:
            text = plaintext.decode("utf-8")
        except UnicodeDecodeError:
            log.warning("bot: non-UTF8 message from %s, ignoring", cell_id[:8])
            return

        m = _CARD_RE.match(text)
        if m:
            self._known_pubkeys[cell_id] = bytes.fromhex(m.group(4))
            text = text[m.end():]
        if cell_id not in self._known_pubkeys:
            log.warning("bot: no enc_pubkey for %s (no card: prefix, no prior "
                        "contact) — can't reply", cell_id[:8])
            return

        if text.startswith("chunk:"):
            await self._on_file_chunk(cell_id, node_id, text)
            return

        provider, key, _ = parse_ai_line(text, AI_CHECK_PREFIX)
        if provider is not None:
            code = await self._check(provider, key)
            log.info("bot: key check from %s provider=%s -> %s", cell_id[:8], provider, code)
            await self._reply(cell_id, node_id, f"ai-check-result:{provider}:{code}", silent=True)
            return

        provider, key, text = parse_ai_line(text, AI_KEY_PREFIX)
        lang, text = take_lang_line(text)
        if lang:
            self._langs[cell_id] = lang
        wait, text = take_wait_line(text)
        if wait:
            self._waits[cell_id] = wait
        tokens, text = take_tokens_line(text)
        if tokens:
            self._tokens[cell_id] = tokens
        _, text = strip_prefixes(text)   # reply:/slavonic: — the bot answers the bare text
        if not provider or not key:
            if not text.startswith(_CONTROL_PREFIXES):
                await self._reply(cell_id, node_id, "ai-error:no_key:", silent=True)
            return

        # Message text is never logged (same rule as the app's nlog) — only its length.
        log.info("bot: message from %s provider=%s len=%d", cell_id[:8], provider, len(text))
        try:
            async with self._typing(cell_id, node_id):
                reply_text = await self._ask_ai(cell_id, provider, key, text)
        except ai.AIError as e:
            log.info("bot: %s call for %s failed: %s", provider, cell_id[:8], e.code)
            await self._reply(cell_id, node_id, f"ai-error:{e.code}:{provider}", silent=True)
            return
        await self._reply(cell_id, node_id, reply_text)

    # --- files ---

    async def _on_file_chunk(self, cell_id: str, node_id: str, text: str):
        m = _CHUNK_RE.match(text)
        if not m:
            return
        tid, index, total, slot = m.group(1), int(m.group(2)), int(m.group(3)), int(m.group(4))
        body = text[m.end():]
        self._drop_idle()
        key_ = (cell_id, tid)
        if key_ in self._ignored:
            return
        a = self._assemblies.get(key_)
        if a is None:
            if not (1 < total <= MEDIA_MAX_BYTES[ai.VIDEO] // 1024 + 2) or not (0 < slot <= MAX_SLOT):
                return
            if sum(1 for (c, _) in self._assemblies if c == cell_id) >= MAX_PENDING_PER_SENDER:
                log.info("bot: too many unfinished files from %s — fragment ignored", cell_id[:8])
                return
            fd, path = tempfile.mkstemp(prefix="nevod-bot-")
            os.close(fd)
            a = self._assemblies[key_] = _Assembly(path, total, slot)
        if index >= a.total or index in a.got or a.total != total or a.slot != slot:
            return
        a.touched = time.monotonic()
        if index == 0:
            lines = body.split("\n")
            tag, _, rest = lines[0].partition(":")
            a.tag = tag
            a.mime = rest.split(";", 1)[0].strip().lower()
            for line in lines[1:]:
                p, k, _ = parse_ai_line(line, AI_KEY_PREFIX)
                if p is not None:
                    a.provider, a.key = p, k
                lang, _ = take_lang_line(line)
                if lang:
                    self._langs[cell_id] = lang
                wait, _ = take_wait_line(line)
                if wait:
                    self._waits[cell_id] = wait
                tokens, _ = take_tokens_line(line)
                if tokens:
                    self._tokens[cell_id] = tokens
            if tag != "stream":          # an avatar or anything else that isn't a chat file
                self._forget(key_)
                self._ignored[key_] = time.monotonic()
                return
        else:
            try:
                raw = base64.b64decode(body, validate=False)
            except (binascii.Error, ValueError):
                self._forget(key_)
                return
            a.size += len(raw)
            if a.size > MEDIA_MAX_BYTES[ai.VIDEO]:
                self._forget(key_)
                await self._reply(cell_id, node_id, "ai-error:too_large:", silent=True)
                return
            with open(a.path, "r+b") as f:
                f.seek((index - 1) * a.slot)
                f.write(raw)
        a.got.add(index)
        if a.complete:
            self._assemblies.pop(key_, None)
            try:
                await self._answer_file(cell_id, node_id, a)
            finally:
                _remove(a.path)

    async def _answer_file(self, cell_id: str, node_id: str, a: _Assembly):
        if not a.provider or not a.key:
            await self._reply(cell_id, node_id, "ai-error:no_key:", silent=True)
            return
        kind = ai.media_kind(a.mime or "")
        if kind is None:
            await self._reply(cell_id, node_id, f"ai-error:unsupported_file:{a.provider}", silent=True)
            return
        if a.size > MEDIA_MAX_BYTES[kind]:
            await self._reply(cell_id, node_id, f"ai-error:too_large:{a.provider}", silent=True)
            return
        if not ai.supports(a.provider, kind):
            await self._reply(cell_id, node_id, f"ai-error:unsupported_{kind}:{a.provider}", silent=True)
            return
        with open(a.path, "rb") as f:
            data = f.read()
        log.info("bot: %s from %s provider=%s size=%d", kind, cell_id[:8], a.provider, len(data))
        try:
            async with self._typing(cell_id, node_id):
                reply_text = await self._ask_ai_media(cell_id, a.provider, a.key, kind, a.mime, data)
        except ai.AIError as e:
            log.info("bot: %s %s call for %s failed: %s", a.provider, kind, cell_id[:8], e.code)
            await self._reply(cell_id, node_id, f"ai-error:{e.code}:{a.provider}", silent=True)
            return
        await self._reply(cell_id, node_id, reply_text)

    async def _ask_ai_media(self, cell_id: str, provider: str, key: str, kind: str,
                            mime: str, data: bytes) -> str:
        if provider not in self._providers:
            raise ai.AIError("unsupported_provider")
        model = self._models.get(provider)
        if not model:
            model = await ai.check_key(self._http, provider, key, self._preferred.get(provider))
            self._models[provider] = model
        history = self._history.setdefault(cell_id, [])
        reply = await self._waited(cell_id, provider, key, model, lambda m: ai.chat_media(
            self._http, provider, key, m, self._prompt_for(cell_id),
            self._wire_history(provider, history), kind, mime, data, MEDIA_PROMPTS[kind],
            self._tokens.get(cell_id, ai.MAX_TOKENS)))
        # A voice message or video stays in the history only as a placeholder (the answer
        # carries the transcript / description). A photo is kept in RAM for follow-up
        # questions ("translate it into Russian") — the latest one per user only, for at most
        # PHOTO_MEMORY_SECONDS and while it is within the short history (WORK_PLAN 28).
        turn = {"role": "user", "content": MEDIA_HISTORY_TEXT[kind]}
        if kind == ai.IMAGE:
            for e in history:
                e.pop("image", None)
            turn["image"] = (mime, data, time.monotonic())
        history.append(turn)
        history.append({"role": "assistant", "content": reply})
        del history[:-MAX_HISTORY_MESSAGES]
        return reply

    def _wire_history(self, provider: str, history: List[dict]) -> List[dict]:
        """The short history as the provider gets it: plain text turns, plus the remembered
        photo (if still fresh) back in its turn. An expired photo is dropped from RAM here."""
        now = time.monotonic()
        out = []
        for e in history:
            img = e.get("image")
            if img and now - img[2] > PHOTO_MEMORY_SECONDS:
                e.pop("image", None)
                img = None
            if img:
                out.append(ai.image_turn(provider, img[0], img[1], e["content"]))
            else:
                out.append({"role": e["role"], "content": e["content"]})
        return out

    def _prompt_for(self, cell_id: str) -> str:
        """The bot's instruction + the user's app language (WORK_PLAN 30): answers come in it
        unless the user asks for another one; a translator translates into it by default."""
        lang = self._langs.get(cell_id)
        if not lang:
            return self._system_prompt
        name = LANG_NAMES.get(lang, f"the language with code '{lang}'")
        return (f"{self._system_prompt}\n\nThe user's app is set to {name}. Reply in {name} "
                f"unless the user asks for another language. If you translate, translate into "
                f"{name} by default; if the text is already in {name}, translate it into English "
                f"unless the user asks otherwise.")

    def _forget(self, key_: Tuple[str, str]):
        a = self._assemblies.pop(key_, None)
        if a:
            _remove(a.path)

    def _drop_idle(self):
        now = time.monotonic()
        for key_ in [k for k, t in self._ignored.items() if now - t > MEDIA_IDLE_SECONDS]:
            del self._ignored[key_]
        for key_ in [k for k, a in self._assemblies.items() if now - a.touched > MEDIA_IDLE_SECONDS]:
            log.info("bot: unfinished file from %s dropped (idle)", key_[0][:8])
            self._forget(key_)

    async def _check(self, provider: str, key: str) -> str:
        if provider not in self._providers:
            return "unsupported_provider"
        if not key:
            return "invalid_key"
        try:
            self._models[provider] = await ai.check_key(self._http, provider, key,
                                                        self._preferred.get(provider))
        except ai.AIError as e:
            return e.code
        return "ok"

    async def _waited(self, cell_id: str, provider: str, key: str, model: str, call):
        """call(model) -> the provider call. Runs it within the wait the user chose (ai-wait:).
        Provider overloaded (503/529, AIError.overloaded) -> repeat after 3, 6, 12… s; once half
        the wait is gone, one try with the lighter model (Flash-Lite), then the main one again
        (user decision 2026-11-23, option 2). Out of time -> provider_unavailable, as before."""
        loop = asyncio.get_running_loop()
        secs = self._waits.get(cell_id, DEFAULT_WAIT_SECONDS)
        deadline = loop.time() + secs
        delay, lite_tried, current = RETRY_FIRST_DELAY, False, model
        while True:
            left = deadline - loop.time()
            if left <= 0:
                break
            try:
                return await asyncio.wait_for(call(current), timeout=left)
            except asyncio.TimeoutError:
                break
            except ai.AIError as e:
                if not e.overloaded:
                    raise
            current = model
            if not lite_tried and deadline - loop.time() <= secs / 2:
                lite_tried = True
                try:
                    lite = await ai.lite_model(self._http, provider, key)
                except ai.AIError:
                    lite = None
                if lite and lite != model:
                    log.info("bot: %s %s still overloaded — one try with %s for %s",
                             provider, model, lite, cell_id[:8])
                    current = lite
                    continue
            pause = min(delay, deadline - loop.time())
            if pause <= 0:
                break
            log.info("bot: %s %s overloaded — again in %.0f s for %s", provider, current, pause, cell_id[:8])
            await asyncio.sleep(pause)
            delay = min(delay * 2, RETRY_MAX_DELAY)
        log.info("bot: %s gave no answer within %d s (user's wait) for %s", provider, secs, cell_id[:8])
        raise ai.AIError("provider_unavailable")

    async def _ask_ai(self, cell_id: str, provider: str, key: str, text: str) -> str:
        """Split out from _on_message so tests can stub this one call without
        spending real API budget or needing a live key."""
        if provider not in self._providers:
            raise ai.AIError("unsupported_provider")
        model = self._models.get(provider)
        if not model:   # e.g. the bot restarted since the user's key check
            model = await ai.check_key(self._http, provider, key, self._preferred.get(provider))
            self._models[provider] = model
        history = self._history.setdefault(cell_id, [])
        history.append({"role": "user", "content": text})
        del history[:-MAX_HISTORY_MESSAGES]
        try:
            reply = await self._waited(cell_id, provider, key, model, lambda m: ai.chat(
                self._http, provider, key, m, self._prompt_for(cell_id),
                self._wire_history(provider, history), self._tokens.get(cell_id, ai.MAX_TOKENS)))
        except ai.AIError:
            history.pop()   # keep user/assistant turns paired for the next attempt
            raise
        history.append({"role": "assistant", "content": reply})
        del history[:-MAX_HISTORY_MESSAGES]
        return reply


def _remove(path: str):
    try:
        os.remove(path)
    except OSError:
        pass


# ─── entrypoint ─────────────────────────────────────────────────────────

def _load_or_create_identity(path: Path, name: str) -> CellIdentity:
    if path.exists():
        return CellIdentity.load(str(path))
    identity = CellIdentity.generate(name=name)
    identity.save(str(path))
    log.info("generated new bot identity at %s", path)
    return identity


def _load_allowed_cells(inline: Optional[str], file_path: Optional[str]) -> Optional[Set[str]]:
    """None (the default, if neither flag is given) means open to everyone."""
    if not inline and not file_path:
        return None
    cells: Set[str] = set()
    if inline:
        cells.update(c.strip().lower() for c in inline.split(",") if c.strip())
    if file_path:
        with open(file_path, encoding="utf-8") as f:
            cells.update(line.strip().lower() for line in f if line.strip())
    return cells


def _resolve_system_prompt(inline: Optional[str], file_path: Optional[str]) -> str:
    if inline:
        return inline
    if file_path:
        return Path(file_path).read_text(encoding="utf-8").strip()
    return DEFAULT_SYSTEM_PROMPT


async def _main():
    parser = argparse.ArgumentParser(
        description="Nevod AI-agent connector (Cluster Б) — generic, persona set via flags")
    parser.add_argument("--node", required=True, help="host:port of the node to connect to")
    parser.add_argument("--fingerprint", default=None, help="expected TLS fingerprint (optional)")
    parser.add_argument("--identity", default="bot_identity.json",
                        help="path to this bot's cell identity file (created on first run)")
    parser.add_argument("--name", default=DEFAULT_NAME,
                        help="display name for this bot's identity (only used on first run)")
    parser.add_argument("--providers", default=",".join(ai.PROVIDERS),
                        help="comma-separated providers this bot accepts user keys for "
                             "(default: all three) - must match the providers ticked "
                             "when publishing it in the admin panel")
    for p in ai.PROVIDERS:
        parser.add_argument(f"--{p}-model", default=None,
                            help=f"preferred {p} model (default {ai.DEFAULT_MODELS[p]}; if the "
                                 "user's key can't see it, the newest model of that family)")
    parser.add_argument("--system-prompt", default=None,
                        help="inline system prompt text (overrides --system-prompt-file)")
    parser.add_argument("--system-prompt-file", default=None,
                        help="path to a text file containing the system prompt "
                             "(default: a generic no-tools assistant prompt)")
    parser.add_argument("--allowed-cells", default=None,
                        help="comma-separated hex cell_ids allowed to message this bot "
                             "(default: open to everyone)")
    parser.add_argument("--allowed-cells-file", default=None,
                        help="path to a file with one allowed cell_id per line "
                             "(combines with --allowed-cells)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    providers = tuple(p.strip() for p in args.providers.split(",") if p.strip())
    unknown = [p for p in providers if p not in ai.PROVIDERS]
    if unknown or not providers:
        parser.error(f"--providers: unknown {unknown}, choose from {', '.join(ai.PROVIDERS)}")
    models = {p: getattr(args, f"{p}_model") for p in ai.PROVIDERS if getattr(args, f"{p}_model")}

    system_prompt = _resolve_system_prompt(args.system_prompt, args.system_prompt_file)
    allowed_cells = _load_allowed_cells(args.allowed_cells, args.allowed_cells_file)
    log.info("bot allow-list: %s", "open to everyone" if allowed_cells is None
             else f"{len(allowed_cells)} cell(s)")

    identity = _load_or_create_identity(Path(args.identity), args.name)
    log.info("bot cell_id=%s enc_pubkey=%s", identity.cell_id, identity.encryption.public.hex())

    bot = NevdBot(identity, system_prompt=system_prompt, providers=providers, models=models,
                  allowed_cells=allowed_cells)
    await bot.connect(args.node, expected_fingerprint=args.fingerprint)
    log.info("bot connected and listening on %s (user keys: %s) - Ctrl+C to stop",
             args.node, ", ".join(providers))
    print("\nPaste this into Nevod → Contacts → Add Contact → text field to chat with the bot:")
    print(f"  {bot.card}\n")
    try:
        # Exit when the node connection ends (node redeployed, network drop): the bot has no
        # reconnect loop of its own, and Docker's restart policy brings it back connected.
        await bot.client.wait_closed()
        log.warning("bot: connection to the node ended - exiting so the supervisor restarts it")
    finally:
        await bot.close()
    sys.exit(1)


if __name__ == "__main__":
    try:
        asyncio.run(_main())
    except KeyboardInterrupt:
        pass


# Billing: BYOK (decision 2026-09-28) - every call runs on the requesting user's own
# provider key, so the operator pays nothing and needs no budget cap. The bot can't be
# used as a free relay for the same reason: no key, no call.
