"""One-shot CI diagnosis. This commit never produces candidate acceptance evidence."""
import os
from pathlib import Path
import unittest


@unittest.skipUnless(os.environ.get("GITHUB_ACTIONS") == "true", "one-shot hosted diagnosis only")
class NativeReceiptDiagnosis(unittest.TestCase):
    def test_report_synthetic_windows_observations(self):
        try:
            if os.name == "nt":
                os.chdir(Path(__file__).resolve().parent)
                suite = unittest.defaultTestLoader.loadTestsFromNames(
                    ["test_approval_receipts", "test_approval_trust"])
                result = unittest.TextTestRunner(verbosity=2).run(suite)
                print(f"Focused native receipt result: {result.wasSuccessful()}", flush=True)
        finally:
            print("Diagnostic only. No acceptance result for this commit.", flush=True)
            os._exit(2)
