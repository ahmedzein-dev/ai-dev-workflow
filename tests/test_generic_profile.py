"""Exercise generic guidance through the installed profile registry."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from helpers import SKILL


class GenericProfileTest(unittest.TestCase):
    def test_disposable_install_exposes_generic_guidance_without_selection(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            home = root / "home"
            home.mkdir()
            repo = root / "repo"
            repo.mkdir()
            env = dict(os.environ, HOME=str(home), USERPROFILE=str(home), AI_DEV_WORKFLOW_HOME=str(home / "aidw"))
            subprocess.run([sys.executable, str(SKILL / "scripts/install.py"), "--agents", "codex"],
                           env=env, check=True, capture_output=True)
            scripts = home / ".agents/skills/ai-dev-workflow/scripts"
            subprocess.run([sys.executable, "-B", "-c", """
from pathlib import Path
from aidw.profiles import inspect_profiles
repo = Path.cwd()
report = inspect_profiles(repo)
assert not report.issues
profile, = [p for p in report.profiles if p.id == 'generic']
assert sorted(p.id for p in report.profiles) == sorted(p.id for p in report.profiles if p.origin == 'shipped')
assert profile.id == 'generic' and profile.origin == 'shipped'
assert set(profile.data['topics']) >= {'purpose', 'impact', 'contracts', 'behavior', 'quality', 'verification'}
assert '## Small correction' in profile.guides['guidance.md']
assert '## Unfamiliar domain' in profile.guides['guidance.md']
assert not profile.data['minimum_depth']
assert not list(repo.iterdir())
"""], cwd=repo, env=dict(env, PYTHONPATH=str(scripts)), check=True, capture_output=True)
