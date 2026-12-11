"""Build the offline reader used in the marimo investigation."""

from pathlib import Path

from weekend.build import document

if __name__ == "__main__":
    dest = Path(__file__).parent / "site"
    dest.mkdir(exist_ok=True)
    (dest / "index.html").write_text(document(), encoding="utf8")
