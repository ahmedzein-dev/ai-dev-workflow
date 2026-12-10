"""One-shot CI diagnosis. This commit never produces candidate acceptance evidence."""
import os
from pathlib import Path
import runpy
import unittest


@unittest.skipUnless(os.environ.get("GITHUB_ACTIONS") == "true", "one-shot hosted diagnosis only")
class NativeReceiptDiagnosis(unittest.TestCase):
    def test_report_synthetic_windows_observations(self):
        try:
            if os.name == "nt":
                root = Path(__file__).resolve().parent.parent
                os.chdir(root)
                runpy.run_path(str(root / ".ai-dev-workflow/tasks/signed-approval-receipts-f2-3-2/evidence/windows-diagnostic.py"), run_name="__main__")
        finally:
            print("Diagnostic only. No acceptance result for this commit.", flush=True)
            os._exit(2)
