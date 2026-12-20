"""A cancelled chunk read must release its SQLite cursor before propagating."""
import unittest
from unittest.mock import Mock, patch

from operations import Cancelled
from vault2 import ChunkVault


class CursorCleanupTests(unittest.TestCase):
    def test_checkpoint_exception_releases_cursor(self):
        vault = ChunkVault.__new__(ChunkVault)
        vault.db = Mock()
        cursor = vault.db.execute.return_value
        cursor.fetchone.return_value = (0, b"synthetic ciphertext")
        with patch("vault2.checkpoint", side_effect=Cancelled):
            with self.assertRaises(Cancelled):
                next(vault._chunks("unused", {"size": 1}))
        cursor.close.assert_called_once_with()

    def test_closing_generator_releases_cursor(self):
        vault = ChunkVault.__new__(ChunkVault)
        vault.db = Mock()
        vault.key = b"x" * 32
        vault.vid = b"v" * 16
        cursor = vault.db.execute.return_value
        cursor.fetchone.return_value = (0, b"synthetic ciphertext")
        with patch("vault2.unseal", return_value=b"x"):
            chunks = vault._chunks("00" * 16, {"size": 1})
            self.assertEqual(next(chunks), (0, b"x"))
            chunks.close()
        cursor.close.assert_called_once_with()
