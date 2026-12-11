"""Interactive widgets for the abliteration lab.

Every widget is an anywidget, so the same code runs in marimo, Jupyter, VS Code and Colab.
Wrap with `mo.ui.anywidget(...)` in marimo to make its synced state reactive.
"""

from pathlib import Path

import anywidget
import traitlets

_HERE = Path(__file__).parent
_CSS = _HERE / "base.css"


class _Widget(anywidget.AnyWidget):
    _css = _CSS
    data = traitlets.Dict().tag(sync=True)


class GrandTour(_Widget):
    _esm = _HERE / "grandtour.js"
    mode = traitlets.Unicode("tour").tag(sync=True)
    separation = traitlets.Float(0.0).tag(sync=True)


class Flythrough(_Widget):
    _esm = _HERE / "flythrough.js"
    layer = traitlets.Int(0).tag(sync=True)


class TokenHeatmap(_Widget):
    _esm = _HERE / "heatmap.js"
    selected = traitlets.Int(0).tag(sync=True)


class LogitLens(_Widget):
    _esm = _HERE / "logitlens.js"
    layer = traitlets.Int(0).tag(sync=True)


class SteeringDial(_Widget):
    _esm = _HERE / "steering.js"
    alpha = traitlets.Float(0.0).tag(sync=True)


class WeightSurgery(_Widget):
    _esm = _HERE / "surgery.js"


class Tradeoff(_Widget):
    _esm = _HERE / "tradeoff.js"
