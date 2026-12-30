"""Repository addresses and branches round-trip independently of the GUI."""
import unittest

from library_manager.config import Config


class RepoSettingsTests(unittest.TestCase):
    def test_display_and_fetch_urls(self):
        page = "https://github.com/example/parts"
        for address in ("example/parts", "example/parts.git", page, page + ".git", page + "/"):
            with self.subTest(address=address):
                self.assertEqual(Config.remote_fields(address, "release"), (page, "release"))
                self.assertEqual(Config.normalize_remote_repo_url(address), page + ".git")
                self.assertEqual(Config.parse_remote_db_url(address), ("example", "parts", ""))

    def test_pasted_branch_links(self):
        page = "https://github.com/example/parts"
        for address in ("example/parts@fix/diodes", page + "/tree/fix/diodes/", page + ".git@fix/diodes"):
            with self.subTest(address=address):
                self.assertEqual(Config.remote_fields(address, "main"), (page, "fix/diodes"))
                self.assertEqual(Config.normalize_remote_repo_url(address), page + ".git")
                self.assertEqual(Config.parse_remote_db_url(address), ("example", "parts", "fix/diodes"))

    def test_preserve_transport_and_host(self):
        for address in ("git@github.com:example/parts.git", "ssh://git@github.com/example/parts",
                        "https://git.example.org/team/parts.git", "git@git.example.org:team/parts.git"):
            with self.subTest(address=address):
                self.assertEqual(Config.remote_fields(address, "main"), (address, "main"))
                self.assertEqual(Config.normalize_remote_repo_url(address), address)
                if "github.com" in address:
                    self.assertEqual(Config.parse_remote_db_url(address), ("example", "parts", ""))
                else:
                    self.assertEqual(Config.parse_remote_db_url(address), ("", "", ""))
