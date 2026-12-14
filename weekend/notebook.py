"""Native marimo chapter widgets sharing one browser-side experiment state."""

import re
import uuid

import anywidget
import traitlets

from weekend.build import HERE, payload


def chapters():
    """The six complete sections are also used in the standalone document."""
    source = (HERE / "continuous.html").read_text(encoding="utf8")
    sections = re.findall(r'(<section\b(?=[^>]*\bdata-chapter="[0-5]").*?</section>)', source, re.S)
    if len(sections) != 6:
        raise ValueError("Expected six complete reader chapters")
    return sections


class NarrativeCell(anywidget.AnyWidget):
    data = traitlets.Dict().tag(sync=True)
    html = traitlets.Unicode().tag(sync=True)
    run_id = traitlets.Unicode().tag(sync=True)

    _css = (HERE / "continuous.css").read_text(encoding="utf8")
    _esm = (
        (HERE / "charts.js").read_text(encoding="utf8")
        + "\n"
        + (HERE / "trace.js").read_text(encoding="utf8")
        + "\n"
        + (HERE / "continuous.js").read_text(encoding="utf8")
        + r"""
export function render({model, el}) {
  const registry = window.__weekendNotebookRuns ||= new Map();
  const key = model.get('run_id');
  let run = registry.get(key);
  if (!run) {
    run = {bus: window.WeekendReader.createBus(model.get('data')), count: 0};
    registry.set(key, run);
  }
  run.count++;
  const root = document.createElement('div');
  root.className = 'weekend';
  root.dataset.reader = '';
  root.innerHTML = model.get('html');
  el.append(root);
  const dispose = window.WeekendReader.mount(root, model.get('data'), run.bus, {native: true});
  return () => {
    if (typeof dispose === 'function') dispose();
    root.remove();
    if (--run.count === 0) registry.delete(key);
  };
}
"""
    )


def notebook_cells():
    measurements = payload()
    run_id = uuid.uuid4().hex
    return [NarrativeCell(data=measurements, html=html, run_id=run_id) for html in chapters()]
