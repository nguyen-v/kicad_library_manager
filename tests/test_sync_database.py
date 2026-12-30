from pathlib import Path
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from library_manager.ui import git_ops


@unittest.skipUnless(git_ops.fcntl, "POSIX file locks")
class DatabaseRefreshTests(unittest.TestCase):
    def test_refresh_open_file_after_checkout(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["git", "init", "-q", folder], check=True)
            db = Path(folder) / "Database/parts.sqlite"
            db.parent.mkdir()
            handle = sqlite3.connect(db)
            try:
                handle.execute("CREATE TABLE parts (id INTEGER)")
                handle.commit()
                inode = db.stat().st_ino
                other = db.with_suffix(".new")
                replacement = sqlite3.connect(other)
                try:
                    handle.backup(replacement)
                    replacement.execute("INSERT INTO parts VALUES (1)")
                    replacement.commit()
                finally:
                    replacement.close()
                expected = other.read_bytes()

                @git_ops.keeps_database_file
                def checkout(repo_path):
                    other.replace(db)
                    return "updated"

                self.assertEqual(checkout(folder), "updated")
                self.assertEqual(db.stat().st_ino, inode)
                self.assertEqual(db.read_bytes(), expected)
                self.assertEqual(handle.execute("SELECT * FROM parts").fetchall(), [(1,)])
            finally:
                handle.close()

    def test_no_lock_leaves_git_replacement_intact(self):
        with tempfile.TemporaryDirectory() as folder:
            subprocess.run(["git", "init", "-q", folder], check=True)
            db = Path(folder) / "Database/parts.sqlite"
            db.parent.mkdir()
            db.write_bytes(b"old")

            @git_ops.keeps_database_file
            def checkout(repo_path):
                db.unlink()
                db.write_bytes(b"new")

            with db.open("rb") as reader, patch.object(git_ops, "_lock_like_sqlite", side_effect=OSError):
                checkout(folder)
                self.assertEqual(reader.read(), b"old")
            self.assertEqual(db.read_bytes(), b"new")
