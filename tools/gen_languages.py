"""Generate ui/data/languages.js from zimo_scribe/languages.py (run after editing the list)."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from zimo_scribe.languages import LANGUAGES  # noqa: E402

out = ROOT / "ui" / "data" / "languages.js"
out.write_text("window.LANGUAGES = " + json.dumps(LANGUAGES, ensure_ascii=False, indent=0) + ";\n", encoding="utf-8")
print("wrote", out)
