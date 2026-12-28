from pathlib import Path
import shutil
import subprocess

import pytest


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js needed for the browser matcher")
def test_browser_flange_candidates():
    subprocess.run(["node", "tests/matcher-ui.cjs"], cwd=Path(__file__).resolve().parents[1], check=True)
