"""«Напомнить об обновлении» on the admin panel's Обзор — node/update_reminder.py and
AdminServer._handle_update_reminder_list/_send."""

import asyncio
import os

from aiohttp.test_utils import TestClient, TestServer

from node import update_reminder as ur
from node.admin import AdminServer
from tests.test_admin import PASSWORD, _auth_header
from tests.test_administrator import connect, make_node


class TestVersions:
    def test_parse_target(self):
        assert ur.parse_target("1.4") == (1, 4, 0)
        assert ur.parse_target(" 2.0.1 ") == (2, 0, 1)
        for bad in ("", "1.4 (297)", "v1.4", "1..4", "1.4.0.1", None):
            assert ur.parse_target(bad) is None

    def test_is_older(self):
        t = ur.parse_target("1.4")
        assert ur.is_older("", t)              # no version = app before 1.4
        assert ur.is_older("1.3 (280)", t)
        assert not ur.is_older("1.4 (297)", t)
        assert not ur.is_older("1.10", t)      # numeric, not string order
        assert not ur.is_older("2.0", t)

    def test_language(self):
        assert ur.message_lang("de") == "de"
        assert ur.message_lang("pl") == "en"   # not an app language
        assert ur.message_lang("") == "en"     # unknown (app before 1.3)
        text = ur.message_text("ru", "1.4")
        assert "1.4" in text and ur.APP_STORE_URL in text
        assert set(ur.TEXTS) == {"en", "uk", "ru", "de", "tr", "es", "it", "fr"}


class TestAdminReminder:
    async def test_list_and_send(self, tmp_path):
        node = await make_node(tmp_path, 40)
        await node.start()
        admin = TestClient(TestServer(AdminServer(node, password=PASSWORD)._make_app()))
        await admin.start_server()
        received: list = []
        alice = await connect(node, "Alice", received)
        try:
            st = node.storage
            await st.register_cell(alice.cell_id, alice.identity.signing.public,
                                   alice.identity.encryption.public, lang="de",
                                   app_version="1.3 (280)")
            bob, carol, bot = (os.urandom(32).hex() for _ in range(3))
            await st.register_cell(bob, os.urandom(32), os.urandom(32), app_version="1.4 (297)")
            await st.register_cell(carol, os.urandom(32), os.urandom(32), lang="pl")
            await st.register_cell(bot, os.urandom(32), os.urandom(32))
            await st.save_ai_bot(bot, "Bot", "", "", ["anthropic"])

            r = await admin.get("/nevod-admin/api/update-reminder?version=1.4", headers=_auth_header())
            data = await r.json()
            got = {c["cell_id"]: c["message_lang"] for c in data["recipients"]}
            # Not Bob (1.4), not the AI bot, not the administrator/registrar cells.
            assert got == {alice.cell_id: "de", carol: "en"}

            r = await admin.get("/nevod-admin/api/update-reminder?version=x", headers=_auth_header())
            assert (await r.json())["ok"] is False

            # Bob is asked for but doesn't qualify; Carol isn't chosen.
            r = await admin.post("/nevod-admin/api/update-reminder", headers=_auth_header(),
                                 json={"version": "1.4", "cell_ids": [alice.cell_id, bob]})
            assert await r.json() == {"ok": True, "sent": 1, "failed": 0}
            await asyncio.sleep(0.2)
            assert received and received[-1][1].decode() == ur.message_text("de", "1.4")
            assert received[-1][0].startswith(node.administrator_info()["cell_id"] + "@")
            assert await st.get_appeal_thread(bob) == []
            assert await st.get_appeal_thread(carol) == []
        finally:
            await alice.disconnect()
            await admin.close()
            await node.stop()
