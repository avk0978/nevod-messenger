"""
Tests for node/bot.py's wire-level "card:" prefix handling (the SAME
convention NevdClient.swift/Models.swift already use — see that module's
docstring), the BYOK ai-key:/ai-check: lines, and the message round-trip
through a real node. The provider call (_ask_ai / check_key) is stubbed: this suite verifies
the crypto/wire path (real infrastructure this project owns), not a
third-party LLM API's behavior, and avoids spending real API budget in test
runs.
"""

import asyncio
import pytest

from node.identity import CellIdentity
from node.node import Node
from node.client import CellClient
from node import ai_providers
from node.bot import (
    NevdBot, wrap_card, card_string, strip_prefixes, parse_ai_line,
    _load_allowed_cells, _resolve_system_prompt, DEFAULT_SYSTEM_PROMPT,
)


BASE = 19500


def addr(offset: int) -> str:
    return f"127.0.0.1:{BASE + offset}"


async def make_node(tmp_path, offset: int) -> Node:
    address = addr(offset)
    id_path = str(tmp_path / f"n{offset}.json")
    db_path = str(tmp_path / f"n{offset}.db")
    return await Node.create_genesis(address, id_path, db_path, access="open")


class TestCardPrefix:
    def test_wrap_and_strip_roundtrip(self):
        pk = bytes(range(32))
        wrapped = wrap_card("aa" * 32, "127.0.0.1:9999", "bb" * 32, pk, "hello there")
        sender_pk, text = strip_prefixes(wrapped)
        assert sender_pk == pk
        assert text == "hello there"

    def test_strip_without_prefix_returns_none(self):
        sender_pk, text = strip_prefixes("just plain text")
        assert sender_pk is None
        assert text == "just plain text"

    def test_strip_handles_reply_and_slavonic_chain(self):
        # mirrors NevdClient.swift's own nesting order: card outermost, then
        # reply:, then slavonic:
        pk = bytes(range(32))
        wrapped = wrap_card("aa" * 32, "127.0.0.1:9999", "bb" * 32, pk,
                            "reply:abc123\nslavonic:\nПривет")
        sender_pk, text = strip_prefixes(wrapped)
        assert sender_pk == pk
        assert text == "Привет"

    def test_card_string_matches_wrap_card_body(self):
        pk = bytes(range(32))
        bare = card_string("aa" * 32, "127.0.0.1:9999", "bb" * 32, pk)
        wrapped = wrap_card("aa" * 32, "127.0.0.1:9999", "bb" * 32, pk, "x")
        assert wrapped == f"card:{bare}\nx"


class TestCliHelpers:
    def test_no_allow_list_flags_means_open(self):
        assert _load_allowed_cells(None, None) is None

    def test_inline_allow_list_parsed_lowercased(self):
        cells = _load_allowed_cells("AA11, bb22 ,cc33", None)
        assert cells == {"aa11", "bb22", "cc33"}

    def test_allow_list_file_merges_with_inline(self, tmp_path):
        f = tmp_path / "allowed.txt"
        f.write_text("dd44\nee55\n", encoding="utf-8")
        cells = _load_allowed_cells("aa11", str(f))
        assert cells == {"aa11", "dd44", "ee55"}

    def test_default_system_prompt_used_when_nothing_given(self):
        assert _resolve_system_prompt(None, None) == DEFAULT_SYSTEM_PROMPT

    def test_inline_system_prompt_wins_over_file(self, tmp_path):
        f = tmp_path / "prompt.txt"
        f.write_text("from file", encoding="utf-8")
        assert _resolve_system_prompt("from flag", str(f)) == "from flag"

    def test_system_prompt_file_used_when_no_inline(self, tmp_path):
        f = tmp_path / "prompt.txt"
        f.write_text("  from file  \n", encoding="utf-8")
        assert _resolve_system_prompt(None, str(f)) == "from file"


class _Harness:
    """A real node + the bot + one user cell. The provider call (_ask_ai / _check's HTTP)
    is stubbed: this verifies the wire path, not a third-party API."""

    def __init__(self, tmp_path, offset, **bot_kwargs):
        self.tmp_path, self.offset, self.bot_kwargs = tmp_path, offset, bot_kwargs
        self.received = []

    async def __aenter__(self):
        self.node = await make_node(self.tmp_path, self.offset)
        await self.node.start()
        self.bot_identity = CellIdentity.generate(name="Tolmach")
        self.bot = NevdBot(self.bot_identity, **self.bot_kwargs)
        self.sent = []   # (text, silent) of everything the bot sent
        real_send = self.bot.client.send

        self.typing_sent = 0

        async def spy(to_cell, to_node, pub, plaintext, silent=False, ptype=None):
            if ptype:
                self.typing_sent += 1
            else:
                self.sent.append((strip_prefixes(plaintext.decode())[1], silent))
            return await real_send(to_cell, to_node, pub, plaintext, silent=silent, ptype=ptype)
        self.bot.client.send = spy
        await self.bot.connect(addr(self.offset))
        self.user_identity = CellIdentity.generate(name="User")
        self.user = CellClient(self.user_identity,
                               on_message=lambda frm, pt: self.received.append(pt.decode()))
        await self.user.connect(addr(self.offset))
        return self

    async def say(self, text):
        msg = wrap_card(self.user.cell_id, addr(self.offset), self.user.node_id,
                        self.user_identity.encryption.public, text)
        await self.user.send(self.bot.client.cell_id, self.node.identity.node_id,
                             self.bot_identity.encryption.public, msg.encode())

    async def wait_reply(self, n=1):
        for _ in range(50):
            if len(self.sent) >= n:
                return
            await asyncio.sleep(0.1)
        raise AssertionError(f"bot sent {len(self.sent)} message(s), expected {n}")

    async def __aexit__(self, *exc):
        await self.bot.close()
        await self.user.disconnect()
        await self.node.stop()


class TestByokBot:
    async def test_message_with_key_gets_answer_on_that_key(self, tmp_path, monkeypatch):
        async with _Harness(tmp_path, 0) as h:
            calls = []

            async def fake_ask(cell_id, provider, key, text):
                calls.append((provider, key, text))
                return f"echo: {text}"
            monkeypatch.setattr(h.bot, "_ask_ai", fake_ask)
            await h.say("ai-key:anthropic:sk-ant-123\nreply:abc\nhello, translate this")
            await h.wait_reply()
            assert calls == [("anthropic", "sk-ant-123", "hello, translate this")]
            assert h.sent == [("echo: hello, translate this", False)]
            for _ in range(30):
                if h.received:
                    break
                await asyncio.sleep(0.1)
            sender_pk, text = strip_prefixes(h.received[0])
            assert sender_pk == h.bot_identity.encryption.public
            assert text == "echo: hello, translate this"

    async def test_message_without_key_gets_silent_no_key(self, tmp_path):
        async with _Harness(tmp_path, 5) as h:
            await h.say("hello")
            await h.wait_reply()
            assert h.sent == [("ai-error:no_key:", True)]

    async def test_control_signal_without_key_gets_no_answer(self, tmp_path):
        async with _Harness(tmp_path, 7) as h:
            await h.say("delete:abc123")
            await asyncio.sleep(0.5)
            assert h.sent == []

    async def test_file_fragment_gets_no_answer(self, tmp_path):
        # An avatar's last fragment, sent by older apps as a plain message (2026-11-02).
        async with _Harness(tmp_path, 8) as h:
            await h.say("chunk:t1:1/1/98304\nAAAA")
            await asyncio.sleep(0.5)
            assert h.sent == []

    async def test_key_check_answers_silently(self, tmp_path, monkeypatch):
        async with _Harness(tmp_path, 20, providers=("anthropic", "gemini")) as h:
            async def fake_check_key(http, provider, key, preferred=None):
                if key != "good":
                    raise ai_providers.AIError("invalid_key")
                return "model-x"
            monkeypatch.setattr(ai_providers, "check_key", fake_check_key)
            await h.say("ai-check:gemini:good")
            await h.say("ai-check:anthropic:bad")
            await h.say("ai-check:openai:good")
            await h.wait_reply(3)
            assert sorted(h.sent) == sorted([("ai-check-result:gemini:ok", True),
                                             ("ai-check-result:anthropic:invalid_key", True),
                                             ("ai-check-result:openai:unsupported_provider", True)])
            assert h.bot._models == {"gemini": "model-x"}

    async def test_provider_error_becomes_silent_code(self, tmp_path, monkeypatch):
        async with _Harness(tmp_path, 25) as h:
            async def failing(cell_id, provider, key, text):
                raise ai_providers.AIError("no_credit")
            monkeypatch.setattr(h.bot, "_ask_ai", failing)
            await h.say("ai-key:openai:sk-1\nhi")
            await h.wait_reply()
            assert h.sent == [("ai-error:no_credit:openai", True)]

    async def test_failing_message_does_not_silence_the_bot(self, tmp_path, monkeypatch):
        # 2026-10-16 on device: one malformed key raised out of the handler, ended the
        # receive loop, and AI Assistant stopped answering everyone.
        async with _Harness(tmp_path, 27) as h:
            calls = []

            async def flaky_check(provider, key):
                calls.append(key)
                if len(calls) == 1:
                    raise UnicodeEncodeError("ascii", key, 0, 1, "boom")
                return "ok"
            monkeypatch.setattr(h.bot, "_check", flaky_check)
            await h.say("ai-check:anthropic:first")
            await h.say("ai-check:anthropic:second")
            await h.wait_reply()
            assert h.sent == [("ai-check-result:anthropic:ok", True)]
            assert calls == ["first", "second"]


class TestAllowList:
    async def test_disallowed_sender_gets_no_reply(self, tmp_path):
        async with _Harness(tmp_path, 10, allowed_cells={"aa" * 32}) as h:
            await h.say("ai-key:anthropic:k\nhi")
            await asyncio.sleep(0.5)
            assert h.sent == []

    async def test_allowed_sender_gets_a_reply(self, tmp_path, monkeypatch):
        async with _Harness(tmp_path, 15) as h:
            h.bot._allowed_cells = {h.user.cell_id}
            monkeypatch.setattr(h.bot, "_ask_ai",
                                lambda c, p, k, t: asyncio.sleep(0, result="ok"))
            await h.say("ai-key:anthropic:k\nhi")
            await h.wait_reply()
            assert h.sent == [("ok", False)]


class TestParseAiLine:
    def test_key_line(self):
        assert parse_ai_line("ai-key:openai:sk-a:b\nrest\nmore", "ai-key:") == \
            ("openai", "sk-a:b", "rest\nmore")

    def test_check_without_newline(self):
        assert parse_ai_line("ai-check:gemini:AIza1", "ai-check:") == ("gemini", "AIza1", "")

    def test_other_text(self):
        assert parse_ai_line("hello", "ai-key:") == (None, None, "hello")


class TestFiles:
    """WORK_PLAN 27: photos, voice messages and videos to a BYOK bot. The app streams a file
    as fragments; the key rides on the header fragment. The provider call is stubbed."""

    @staticmethod
    async def send_file(h, data: bytes, mime: str, key_line="ai-key:gemini:k", slot=4, tid="t9",
                        order=None, tag="stream"):
        import base64 as b64
        parts = [data[i:i + slot] for i in range(0, len(data), slot)] or [b""]
        total = len(parts) + 1
        header = f"{tag}:{mime}" + (f"\n{key_line}" if key_line else "")
        frags = [(0, header)] + [(i + 1, b64.b64encode(p).decode()) for i, p in enumerate(parts)]
        for idx in (order or range(total)):
            i, body = frags[idx]
            await h.say(f"chunk:{tid}:{i}/{total}/{slot}\n{body}")

    async def test_photo_is_assembled_and_answered(self, tmp_path, monkeypatch):
        async with _Harness(tmp_path, 40) as h:
            calls = []

            async def fake(cell_id, provider, key, kind, mime, data):
                calls.append((provider, key, kind, mime, data))
                return "translated"
            monkeypatch.setattr(h.bot, "_ask_ai_media", fake)
            # out of order and with a repeated fragment (resume)
            await self.send_file(h, b"0123456789", "image/jpeg", order=[2, 0, 1, 1, 3])
            await h.wait_reply()
            assert calls == [("gemini", "k", "image", "image/jpeg", b"0123456789")]
            assert h.sent == [("translated", False)]
            assert h.bot._assemblies == {}

    async def test_voice_with_claude_key_says_unsupported(self, tmp_path):
        async with _Harness(tmp_path, 42) as h:
            await self.send_file(h, b"abcdefgh", "audio/m4a", key_line="ai-key:anthropic:k")
            await h.wait_reply()
            assert h.sent == [("ai-error:unsupported_audio:anthropic", True)]

    async def test_video_with_openai_key_says_unsupported(self, tmp_path):
        async with _Harness(tmp_path, 44) as h:
            await self.send_file(h, b"abcdefgh", "video/mp4", key_line="ai-key:openai:k")
            await h.wait_reply()
            assert h.sent == [("ai-error:unsupported_video:openai", True)]

    async def test_file_without_key_gets_no_key(self, tmp_path):
        async with _Harness(tmp_path, 46) as h:
            await self.send_file(h, b"abcdefgh", "image/jpeg", key_line=None)
            await h.wait_reply()
            assert h.sent == [("ai-error:no_key:", True)]

    async def test_avatar_is_ignored(self, tmp_path):
        async with _Harness(tmp_path, 48) as h:
            await self.send_file(h, b"abcdefgh", "image/jpeg", tag="avatar", order=[1, 0, 2])
            await asyncio.sleep(0.5)
            assert h.sent == []
            assert h.bot._assemblies == {}

    async def test_pdf_says_unsupported_file(self, tmp_path):
        async with _Harness(tmp_path, 50) as h:
            await self.send_file(h, b"%PDF-1.4", "application/pdf")
            await h.wait_reply()
            assert h.sent == [("ai-error:unsupported_file:gemini", True)]


class TestChatMediaPayloads:
    """The request each provider gets for a photo / voice message (HTTP stubbed)."""

    class FakeHTTP:
        def __init__(self):
            self.calls = []

        async def request(self, method, url, headers=None, json=None):
            self.calls.append((url, json))
            import httpx
            if "anthropic" in url:
                body = {"content": [{"type": "text", "text": "ok"}]}
            elif "openai" in url:
                body = {"choices": [{"message": {"content": "ok"}}]}
            else:
                body = {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]}
            return httpx.Response(200, json=body)

        async def post(self, url, headers=None, data=None, files=None, **kw):
            import httpx
            self.calls.append((url, data))
            return httpx.Response(200, json={"text": "privet"})

    async def test_claude_photo(self):
        http = self.FakeHTTP()
        out = await ai_providers.chat_media(http, "anthropic", "k", "m", "sys", [], "image",
                                            "image/jpeg", b"\xff\xd8", "p")
        assert out == "ok"
        msg = http.calls[0][1]["messages"][-1]
        assert msg["content"][0]["source"]["media_type"] == "image/jpeg"

    async def test_gemini_voice_inline_as_audio_mp4(self):
        http = self.FakeHTTP()
        await ai_providers.chat_media(http, "gemini", "k", "m", "sys",
                                      [{"role": "user", "content": "hi"}], "audio",
                                      "audio/m4a", b"abc", "p")
        contents = http.calls[0][1]["contents"]
        assert contents[0]["parts"] == [{"text": "hi"}]
        assert contents[-1]["parts"][0]["inline_data"]["mime_type"] == "audio/mp4"

    async def test_openai_voice_transcribed_then_chat(self):
        http = self.FakeHTTP()
        await ai_providers.chat_media(http, "openai", "k", "m", "sys", [], "audio",
                                      "audio/m4a", b"abc", "p")
        assert "audio/transcriptions" in http.calls[0][0]
        assert "privet" in http.calls[1][1]["messages"][-1]["content"]


class TestTyping:
    """WORK_PLAN 26: "typing…" while the AI works; the node delivers it only live."""

    async def test_bot_sends_typing_while_answering(self, tmp_path, monkeypatch):
        async with _Harness(tmp_path, 60) as h:
            got = []
            h.user._dispatch_orig = h.user._dispatch

            async def watch(pkt):
                if pkt.type == "typing":
                    got.append(pkt)
                await h.user._dispatch_orig(pkt)
            h.user._dispatch = watch

            async def slow(cell_id, provider, key, text):
                await asyncio.sleep(0.3)
                return "done"
            monkeypatch.setattr(h.bot, "_ask_ai", slow)
            await h.say("ai-key:gemini:k\nhi")
            await h.wait_reply()
            for _ in range(20):
                if got:
                    break
                await asyncio.sleep(0.05)
            assert h.typing_sent >= 1
            assert got, "the user never received the typing signal"
            assert h.sent == [("done", False)]

    async def test_typing_to_offline_cell_is_not_buffered(self, tmp_path):
        node = await make_node(tmp_path, 62)
        await node.start()
        try:
            a_id, b_id = CellIdentity.generate(name="A"), CellIdentity.generate(name="B")
            a, b = CellClient(a_id), CellClient(b_id)
            await a.connect(addr(62))
            await b.connect(addr(62))
            await b.disconnect()             # B is registered here but offline now
            await asyncio.sleep(0.2)
            await a.send_typing(b_id.cell_id, node.identity.node_id, b_id.encryption.public)
            msg_id = await a.send(b_id.cell_id, node.identity.node_id, b_id.encryption.public, b"hello")
            await asyncio.sleep(0.5)
            import sqlite3
            con = sqlite3.connect(str(tmp_path / "n62.db"))
            ids = [r[0] for r in con.execute("SELECT message_id FROM message_buffer WHERE to_cell=?",
                                             (b_id.cell_id,))]
            con.close()
            assert ids == [msg_id]          # the message waits; the typing signal is gone
            await a.disconnect()
        finally:
            await node.stop()


class TestPhotoMemoryAndLanguage:
    """WORK_PLAN 28: the last photo comes back on a follow-up question (RAM, 10 minutes).
    WORK_PLAN 30: the app's language goes into the instruction."""

    def make_bot(self, monkeypatch):
        bot = NevdBot(CellIdentity.generate(name="T"))
        bot._models = {"anthropic": "m", "gemini": "m"}
        calls = []

        async def fake_chat(http, provider, key, model, system, history, max_tokens=None):
            calls.append((system, history))
            return "ok"
        monkeypatch.setattr(ai_providers, "chat", fake_chat)
        return bot, calls

    async def test_follow_up_carries_the_photo(self, monkeypatch):
        bot, calls = self.make_bot(monkeypatch)
        await bot._ask_ai_media("c1", "anthropic", "k", "image", "image/jpeg", b"\xff\xd8jpg")
        await bot._ask_ai("c1", "anthropic", "k", "translate it into Russian")
        follow = calls[-1][1]
        assert follow[0]["content"][0]["type"] == "image"          # the photo is back
        assert follow[-1] == {"role": "user", "content": "translate it into Russian"}
        assert all("image" not in t for t in follow)                 # no RAM-only keys on the wire

    async def test_photo_forgotten_after_ten_minutes(self, monkeypatch):
        import node.bot as botmod
        bot, calls = self.make_bot(monkeypatch)
        await bot._ask_ai_media("c1", "gemini", "k", "image", "image/jpeg", b"jpg")
        bot._history["c1"][0]["image"] = ("image/jpeg", b"jpg", 0.0)   # long ago
        monkeypatch.setattr(botmod, "PHOTO_MEMORY_SECONDS", 1)
        await bot._ask_ai("c1", "gemini", "k", "and now?")
        assert calls[-1][1][0] == {"role": "user", "content": "[photo]"}
        assert "image" not in bot._history["c1"][0]

    async def test_only_the_latest_photo_is_kept(self, monkeypatch):
        bot, _ = self.make_bot(monkeypatch)
        await bot._ask_ai_media("c1", "gemini", "k", "image", "image/jpeg", b"one")
        await bot._ask_ai_media("c1", "gemini", "k", "image", "image/jpeg", b"two")
        kept = [e["image"][1] for e in bot._history["c1"] if "image" in e]
        assert kept == [b"two"]

    def test_lang_line(self):
        from node.bot import take_lang_line
        assert take_lang_line("ai-lang:ru\nhello") == ("ru", "hello")
        assert take_lang_line("ai-lang:<bad>\nhello") == (None, "hello")
        assert take_lang_line("hello") == (None, "hello")

    def test_wait_line(self):
        from node.bot import take_wait_line
        assert take_wait_line("ai-wait:300\nhello") == (300, "hello")
        assert take_wait_line("ai-wait:5\nhello") == (30, "hello")        # clamped up
        assert take_wait_line("ai-wait:99999\nhello") == (900, "hello")   # clamped down
        assert take_wait_line("ai-wait:x\nhello") == (None, "hello")
        assert take_wait_line("hello") == (None, "hello")

    def test_tokens_line(self):
        from node.bot import take_tokens_line
        assert take_tokens_line("ai-tokens:4000\nhello") == (4000, "hello")
        assert take_tokens_line("ai-tokens:10\nhello") == (1000, "hello")         # clamped up
        assert take_tokens_line("ai-tokens:999999\nhello") == (32000, "hello")    # clamped down
        assert take_tokens_line("ai-tokens:x\nhello") == (None, "hello")
        assert take_tokens_line("hello") == (None, "hello")

    async def test_user_token_limit_reaches_the_provider(self, tmp_path, monkeypatch):
        async with _Harness(tmp_path, 66) as h:
            limits = []

            async def fake_chat(http, provider, key, model, system, history, max_tokens=None):
                limits.append(max_tokens)
                assert history[-1]["content"] in ("привет", "ещё")   # the wire lines are not in the text
                return "ok"
            monkeypatch.setattr(ai_providers, "chat", fake_chat)
            h.bot._models["gemini"] = "m"
            await h.say("ai-key:gemini:k\nai-lang:ru\nai-wait:60\nai-tokens:16000\nпривет")
            await h.wait_reply()
            assert limits == [16000]
            h.sent.clear()
            await h.say("ai-key:gemini:k\nai-lang:ru\nещё")        # an older build: no line
            await h.wait_reply()
            assert limits[-1] == 16000                              # remembered for this user

    async def test_user_wait_cuts_off_the_provider(self, tmp_path, monkeypatch):
        import asyncio as _a
        from node import bot as bot_mod
        monkeypatch.setattr(bot_mod, "WAIT_MIN_SECONDS", 0)
        async with _Harness(tmp_path, 64) as h:
            async def slow_chat(http, provider, key, model, system, history, max_tokens=None):
                await _a.sleep(30)
                return "late"
            monkeypatch.setattr(ai_providers, "chat", slow_chat)
            h.bot._models["gemini"] = "m"
            await h.say("ai-key:gemini:k\nai-lang:ru\nai-wait:1\nпривет")
            await h.wait_reply()
            assert h.sent == [("ai-error:provider_unavailable:gemini", True)]

    async def test_overloaded_provider_is_retried(self, tmp_path, monkeypatch):
        from node import bot as bot_mod
        monkeypatch.setattr(bot_mod, "RETRY_FIRST_DELAY", 0.01)
        async with _Harness(tmp_path, 64) as h:
            tries = []

            async def busy_then_ok(http, provider, key, model, system, history, max_tokens=None):
                tries.append(model)
                if len(tries) < 3:
                    raise ai_providers.AIError("provider_unavailable", overloaded=True)
                return "ok"
            monkeypatch.setattr(ai_providers, "chat", busy_then_ok)
            h.bot._models["gemini"] = "main"
            await h.say("ai-key:gemini:k\nai-lang:ru\nпривет")
            await h.wait_reply()
            assert tries == ["main", "main", "main"]
            assert h.sent == [("ok", False)]

    async def test_lite_model_tried_once_when_still_overloaded(self, tmp_path, monkeypatch):
        from node import bot as bot_mod
        monkeypatch.setattr(bot_mod, "WAIT_MIN_SECONDS", 0)
        monkeypatch.setattr(bot_mod, "RETRY_FIRST_DELAY", 0.3)
        async with _Harness(tmp_path, 64) as h:
            tries = []

            async def busy(http, provider, key, model, system, history, max_tokens=None):
                tries.append(model)
                if model == "gemini-flash-lite-latest":
                    return "lite ok"
                raise ai_providers.AIError("provider_unavailable", overloaded=True)

            async def models(http, provider, key):
                return ["gemini-flash-latest", "gemini-flash-lite-latest"]
            monkeypatch.setattr(ai_providers, "chat", busy)
            monkeypatch.setattr(ai_providers, "list_models", models)
            h.bot._models["gemini"] = "gemini-flash-latest"
            await h.say("ai-key:gemini:k\nai-lang:ru\nai-wait:1\nпривет")
            await h.wait_reply()
            assert tries[-1] == "gemini-flash-lite-latest"
            assert tries.count("gemini-flash-lite-latest") == 1
            assert h.sent == [("lite ok", False)]

    def test_pick_lite_model(self):
        assert ai_providers.pick_lite_model("gemini", ["gemini-flash-lite-latest"]) == "gemini-flash-lite-latest"
        assert ai_providers.pick_lite_model("gemini", ["gemini-2.5-flash-lite", "gemini-3.0-flash-lite",
                                                        "gemini-3.1-flash-lite-preview"]) == "gemini-3.0-flash-lite"
        assert ai_providers.pick_lite_model("anthropic", ["claude-haiku-5"]) is None

    async def test_language_goes_into_the_instruction(self, tmp_path, monkeypatch):
        async with _Harness(tmp_path, 64) as h:
            seen = []

            async def fake_chat(http, provider, key, model, system, history, max_tokens=None):
                seen.append(system)
                return "ok"
            monkeypatch.setattr(ai_providers, "chat", fake_chat)
            h.bot._models["gemini"] = "m"
            await h.say("ai-key:gemini:k\nai-lang:ru\nпривет")
            await h.wait_reply()
            assert "set to Russian" in seen[0]
            assert h.sent == [("ok", False)]
