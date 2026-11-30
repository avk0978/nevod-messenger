"""The app version sent with cell_register (app 1.4+, WORK_PLAN 23) — stored and shown to the
administrator; never used to refuse a cell (user decision 2026-11-12)."""

import aiosqlite

from node.node import cell_app_version
from node.storage import Storage


class TestValue:
    def test_ios_format_kept(self):
        assert cell_app_version("1.4 (290)") == "1.4 (290)"
        assert cell_app_version(" 1.4.1 (301) ") == "1.4.1 (301)"
        assert cell_app_version("2.0") == "2.0"

    def test_anything_else_is_unknown(self):
        for bad in (None, "", "  ", "<script>", "v1.4", "1.4 (abc)", "1.4 (290) x",
                    "1" + "2" * 40):
            assert cell_app_version(bad) == ""


class TestStorage:
    async def test_stored_and_listed(self, storage):
        await storage.register_cell("c1", b"s" * 32, b"e" * 32, app_version="1.4 (290)")
        assert (await storage.get_cell("c1")).app_version == "1.4 (290)"
        assert [c.app_version for c in await storage.list_cells()] == ["1.4 (290)"]

    async def test_reconnect_without_version_keeps_it(self, storage):
        await storage.register_cell("c1", b"s" * 32, b"e" * 32, app_version="1.4 (290)")
        await storage.register_cell("c1", b"s" * 32, b"e" * 32)
        assert (await storage.get_cell("c1")).app_version == "1.4 (290)"

    async def test_update_replaces(self, storage):
        await storage.register_cell("c1", b"s" * 32, b"e" * 32, app_version="1.4 (290)")
        await storage.register_cell("c1", b"s" * 32, b"e" * 32, app_version="1.4 (291)")
        assert (await storage.get_cell("c1")).app_version == "1.4 (291)"

    async def test_unknown_for_old_app(self, storage):
        await storage.register_cell("c1", b"s" * 32, b"e" * 32, lang="ru")
        assert (await storage.get_cell("c1")).app_version == ""


async def test_existing_database_gets_the_column(tmp_path):
    """A node database from before 1.4 (cells with lang, no app_version) keeps its cells."""
    path = str(tmp_path / "old.db")
    async with aiosqlite.connect(path) as db:
        await db.execute("CREATE TABLE cells (cell_id TEXT PRIMARY KEY, signing_pubkey BLOB NOT NULL,"
                         " enc_pubkey BLOB NOT NULL, registered_at INTEGER NOT NULL,"
                         " is_home INTEGER NOT NULL DEFAULT 1, display_name TEXT NOT NULL DEFAULT '',"
                         " lang TEXT NOT NULL DEFAULT '')")
        await db.execute("INSERT INTO cells VALUES ('old', x'00', x'00', 1, 1, 'Ann', 'ru')")
        await db.commit()
    st = Storage(path)
    await st.open()
    try:
        cell = await st.get_cell("old")
        assert cell is not None and cell.app_version == "" and cell.lang == "ru"
        await st.register_cell("old", b"s" * 32, b"e" * 32, app_version="1.4 (290)")
        assert (await st.get_cell("old")).app_version == "1.4 (290)"
    finally:
        await st.close()
