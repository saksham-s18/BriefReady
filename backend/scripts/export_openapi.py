"""Write the API schema to docs/openapi.json, or with --check verify that it is current."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import Settings
from app.main import create_app

TARGET = Path(__file__).resolve().parents[2] / "docs" / "openapi.json"


def main() -> int:
    schema = create_app(Settings(_env_file=None, environment="test")).openapi()
    text = json.dumps(schema, indent=2, ensure_ascii=False) + "\n"
    if "--check" in sys.argv[1:]:
        current = TARGET.exists() and TARGET.read_text(encoding="utf-8") == text
        print("docs/openapi.json is current." if current else "docs/openapi.json is out of date.")
        return 0 if current else 1
    TARGET.write_text(text, encoding="utf-8")
    print(f"Wrote {TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
