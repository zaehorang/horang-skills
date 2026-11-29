import unittest

from app.menu import role_options
from app.permissions import can


class MenuTest(unittest.TestCase):
    def test_options(self):
        self.assertIn(("admin", "관리자"), role_options())

    def test_viewer_cannot_write(self):
        self.assertFalse(can("viewer", "write"))
