"""Synthetic fixtures only. Never scan or modify a simulator installation."""

import json
import shutil
import sqlite3
import unittest
import uuid
import zipfile
from pathlib import Path
from unittest.mock import patch

import nav


def fixture(folder, cycle):
    folder.mkdir()
    path = folder / nav.db["PMDG"]
    con = sqlite3.connect(path)
    try:
        con.execute("CREATE TABLE tbl_header(current_airac TEXT)")
        con.execute("INSERT INTO tbl_header VALUES (?)", (cycle,))
        for name in ("tbl_airports", "tbl_sids", "tbl_stars"):
            con.execute(f"CREATE TABLE {name}(id INTEGER)")
            con.execute(f"INSERT INTO {name} VALUES (1)")
        con.commit()
    finally:
        con.close()
    (folder / "cycle.json").write_text(json.dumps({"cycle": cycle}), "utf-8")
    return path


class TestNav(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parent / ("tmp-" + uuid.uuid4().hex)
        root.mkdir()
        self.addCleanup(shutil.rmtree, root)
        self.root = root
        self.old = fixture(root / "old", "2404")
        self.new = fixture(root / "new", "2613")
        self.plan = [(self.row("2404"), self.new.parent)]
        self.enterContext(patch.object(nav, "back", root / "backup"))
        self.enterContext(patch.object(nav, "idle"))

    def row(self, cycle):
        return ("test", cycle, "", "PMDG", self.old.parent)

    def archive(self):
        path = self.root / "test.zip"
        with zipfile.ZipFile(path, "w") as z:
            for f in self.new.parent.iterdir():
                z.write(f, "package/NavigationData/" + f.name)
            z.writestr("../unexpected.txt", "ignored")
        return path

    def test_nested_directory(self):
        result = nav.prepare([self.archive()], self.root)
        self.assertEqual(result["PMDG"][1], "2613")
        self.assertFalse((self.root / "unexpected.txt").exists())

    def test_conflicting_cycle(self):
        (self.new.parent / "cycle.json").write_text('{"cycle":"2404"}')
        with self.assertRaises(ValueError):
            nav.prepare([self.archive()], self.root)

    def test_duplicate(self):
        with self.assertRaises(ValueError):
            nav.prepare([self.new, self.new], self.root)

    def test_restore(self):
        backup = nav.commit(self.plan)
        self.assertEqual(nav.info(self.old)[1], "2613")
        with patch.object(nav, "rows", [self.row("2613")]):
            nav.commit(nav.restoreplan(backup))
        self.assertEqual(nav.info(self.old)[1], "2404")

    def test_tampered_backup(self):
        backup = nav.commit(self.plan)
        (backup / "0" / "cycle.json").write_text("{}")
        with patch.object(nav, "rows", [self.row("2613")]):
            with self.assertRaises(ValueError):
                nav.restoreplan(backup)

    def test_rollback(self):
        copy = nav.copy

        def fail(src, dst):
            if src == self.new.parent / "cycle.json":
                raise OSError("simulated write failure")
            copy(src, dst)

        with patch.object(nav, "copy", fail):
            with self.assertRaises(RuntimeError):
                nav.commit(self.plan)
        self.assertEqual(nav.info(self.old)[1], "2404")
