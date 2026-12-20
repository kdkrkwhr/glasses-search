"""Load the three supported suite shapes without running tests recursively."""

import sys
import unittest
from pathlib import Path
from unittest.mock import patch


class DiscoveryTests(unittest.TestCase):
    def test_r14_root_directory_and_module_imports(self):
        root = Path(__file__).resolve().parents[1]

        def discover(directory):
            loader = unittest.TestLoader()
            # Mirror the CLI's start directory without leaking its import path.
            with patch.object(sys, "path", sys.path.copy()):
                suite = loader.discover(str(directory))
            self.assertEqual(loader.errors, [])
            return suite.countTestCases()

        default = discover(root)
        explicit = discover(root / "tests")
        loader = unittest.TestLoader()
        display = loader.loadTestsFromName("tests.test_display")
        self.assertEqual(loader.errors, [])
        self.assertGreater(display.countTestCases(), 0)
        self.assertGreater(default, display.countTestCases())
        self.assertEqual(default, explicit)
