from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_public_contact_routes():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert '"telephone": "+86 187 9561 3962"' in html
    numbers = re.findall(r"https://wa[.]me/(\d+)", html)
    assert len(numbers) >= 4 and set(numbers) == {"8615251509700"}
    assert "https://wa.me/8615251509700?text=" in html
    for name in ("README.md", "llms.txt", "index.html"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert "+86 152 5150 9700" in text
        assert "+86 187 9561 3962" in text
        assert "sales@wxjnhr.com" in text
