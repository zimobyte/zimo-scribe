import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load():
    spec = importlib.util.spec_from_file_location("make_site", ROOT / "tools" / "make-site.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_site_has_structured_data_and_all_languages():
    page = _load().build()
    ld = json.loads(re.findall(r'<script type="application/ld\+json">(.*?)</script>', page, re.S)[0])
    assert {d["@type"] for d in ld} == {"SoftwareApplication", "FAQPage"}
    assert len(ld[1]["mainEntity"]) >= 10
    langs = re.findall(r'<p lang="([\w-]+)"', page)
    assert langs[0] == "en" and "fa" not in langs and len(langs) == 20      # English first; no Persian text on the public pages
    assert "scribe-old" not in page.lower()


def test_published_site_is_current_and_images_exist():
    page = _load().build()
    assert (ROOT / "docs" / "index.html").read_text(encoding="utf-8") == page, "run: python tools/make-site.py"
    for src in re.findall(r'<img src="([^"]+)"', page):
        assert (ROOT / "docs" / src).exists(), src
