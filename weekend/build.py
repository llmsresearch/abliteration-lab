"""Assemble the same offline view for marimo and static hosting."""

import base64
import json
from pathlib import Path

from abliterate.refusal import is_refusal

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data/qwen2.5-1.5b"


def payload():
    def read(path):
        return json.loads(path.read_text(encoding="utf8"))

    paired, small = (read(HERE / f"{key}.json") for key in ("paired", "small"))
    surgery, trade, heat = (
        read(DATA / f"{key}.json") for key in ("surgery", "tradeoff", "heatmap")
    )
    for item in surgery["compare"]:
        item["votes"] = [is_refusal(item[k]) for k in ("before", "after")]
    assert paired["prompts"] == small["prompts"]
    assert paired["rows"] and len(paired["frames"]) == 29
    return dict(
        control=read(HERE / "control.json"),
        pair=paired,
        small=small,
        edit=surgery,
        sweep=[
            {k: v for k, v in row.items() if k != "samples"} for row in trade["sweep"]
        ],
        heat=heat["items"][:32],
        separation=trade["separation"],
    )


def document():
    data = json.dumps(payload(), separators=(",", ":")).replace("<", r"\u003c")
    films = {
        f.stem: base64.b64encode(f.read_bytes()).decode()
        for f in sorted((HERE / "films").glob("*.mp4"))
    }
    return (
        (HERE / "index.html")
        .read_text(encoding="utf8")
        .replace("/*STYLE*/", (HERE / "style.css").read_text(encoding="utf8"))
        .replace("/*CODE*/", (HERE / "story.js").read_text(encoding="utf8"))
        .replace("/*MEASUREMENTS*/", data)
        .replace("/*MOVIES*/", json.dumps(films))
    )
