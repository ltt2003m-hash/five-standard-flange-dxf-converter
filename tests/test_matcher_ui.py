from pathlib import Path
import json
import shutil
import subprocess

import pytest

from flange_dxf_converter import generate_single_flange_dxf, load_flange_records


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js needed for the browser matcher")
def test_browser_flange_candidates():
    subprocess.run(["node", "tests/matcher-ui.cjs"], cwd=Path(__file__).resolve().parents[1], check=True)


@pytest.mark.skipif(not shutil.which("node"), reason="Node.js needed for browser DXF parity")
def test_all_browser_drawings_match_python_reference_geometry():
    script = """
      const html = require("node:fs").readFileSync("index.html", "utf8");
      const js = html.slice(html.indexOf("const FLANGE_DATA"),
        html.indexOf('document.getElementById("f_chord").addEventListener'));
      const ctx = {};
      require("node:vm").runInNewContext(js + ";this.out = FLANGE_DATA.map(buildR12Dxf)", ctx);
      process.stdout.write(JSON.stringify(ctx.out));
    """
    browser = json.loads(subprocess.check_output(
        ["node", "-e", script], cwd=Path(__file__).resolve().parents[1]))
    assert len(browser) == 60
    assert browser == [generate_single_flange_dxf(record) for record in load_flange_records()]
