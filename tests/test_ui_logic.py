"""Headless UI logic tests (not interactive Tk desktop testing)."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock
from app import App, STRINGS


class UILogicTests(unittest.TestCase):
    def test_search_filters_name_and_relative_path_without_mutating_vault(self):
        app = App.__new__(App)
        app.lang = 0
        app.vault = SimpleNamespace(items={
            "one": {"name": "faktura.pdf", "folder": ["Firmowe","2026"], "kind":"file"},
            "two": {"name":"photos.jpg", "kind":"file"},
            "three": {"name":"Portable Browser", "kind":"app", "path":"C:/apps/browser.exe"},
        })
        app.search_var = Mock()
        app.search_var.get.return_value = "  FIRMOWE/2026 "
        app.tree = Mock()
        app.tree.get_children.return_value = ("previous",)
        app.refresh_list()
        app.tree.delete.assert_called_once_with("previous")
        app.tree.insert.assert_called_once_with("", "end", iid="one", values=("Firmowe/2026/faktura.pdf","Plik"))
        self.assertEqual(len(app.vault.items),3)

    def test_locked_search_and_translations(self):
        app = App.__new__(App)
        app.vault = None
        app.tree = Mock()
        app.refresh_list()
        app.tree.insert.assert_not_called()
        for key,pair in STRINGS.items():
            with self.subTest(key=key):
                self.assertEqual(len(pair),2)
                self.assertTrue(all(isinstance(x,str) and x.strip() for x in pair))

    def test_idle_disconnect_even_when_vault_locked(self):
        app=App.__new__(App)
        app.vault=None
        app.drive=Mock()
        app.last=-1000
        app.lock=Mock()
        app.root=Mock()
        app.tick()
        app.lock.assert_called_once()
        app.root.after.assert_called_once()

if __name__ == "__main__":
    unittest.main()
