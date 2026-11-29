from pathlib import Path
import unittest
from unittest.mock import patch

import main


class RuntimePathTests(unittest.TestCase):
    def test_source_assets_are_relative_to_project_not_working_directory(self):
        self.assertEqual(main.resource_root(),Path(main.__file__).resolve().parents[1])

    def test_frozen_assets_are_relative_to_private_bundle(self):
        with patch.object(main.sys,"frozen",True,create=True), patch.object(main.sys,"_MEIPASS",r"C:\isolated\Lulu\_internal",create=True):
            self.assertEqual(main.resource_root(),Path(r"C:\isolated\Lulu\_internal"))
