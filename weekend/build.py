"""Assemble the same offline view for marimo and static hosting."""

import json
from pathlib import Path

from abliterate.refusal import is_refusal

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data/qwen2.5-1.5b"


def payload():
    def read(path):
        return json.loads(path.read_text(encoding="utf8"))

    paired, small = (read(HERE / f"{key}.json") for key in ("paired", "small"))
    trace = read(HERE / "trace.json")
    surgery, trade, heat = (
        read(DATA / f"{key}.json") for key in ("surgery", "tradeoff", "heatmap")
    )
    for item in surgery["compare"]:
        item["votes"] = [is_refusal(item[k]) for k in ("before", "after")]
    assert paired["prompts"] == small["prompts"]
    assert paired["rows"] and len(paired["frames"]) == 29
    assert trace["prompt"] == paired["prompts"][0]
    assert trace["token_ids"] == paired["rows"][0]["ids"]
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
        trace=trace,
    )


def document():
    data = json.dumps(payload(), separators=(",", ":")).replace("<", r"\u003c")
    return (
        (HERE / "continuous.html")
        .read_text(encoding="utf8")
        .replace("/*STYLE*/", (HERE / "continuous.css").read_text(encoding="utf8"))
        .replace("/*CHARTS*/", (HERE / "charts.js").read_text(encoding="utf8"))
        .replace("/*TRACE*/", (HERE / "trace.js").read_text(encoding="utf8"))
        .replace("/*CONTINUOUS*/", (HERE / "continuous.js").read_text(encoding="utf8"))
        .replace("/*MEASUREMENTS*/", data)
    )
