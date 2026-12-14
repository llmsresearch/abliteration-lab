"""Build the zero-install browser version (Tier 1): marimo -> WebAssembly HTML in ./classic_site.

    python build_classic.py && python -m http.server -d classic_site 8000

Everything the notebook reads at runtime is copied into public/, which marimo ships next to the page.
Live mode (PyTorch) is unavailable in the browser; every widget runs on the precomputed data.
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent
PUBLIC = ROOT / "public"

shutil.rmtree(PUBLIC, ignore_errors=True)
shutil.copytree(ROOT / "data", PUBLIC / "data")
shutil.copytree(ROOT / "viz", PUBLIC / "viz", ignore=shutil.ignore_patterns("*.py", "__pycache__"))
(PUBLIC / "abliterate").mkdir(parents=True)
for f in ("__init__.py", "refusal.py", "prompts.py", "frontier.py"):
    shutil.copy(ROOT / "abliterate" / f, PUBLIC / "abliterate" / f)

subprocess.run([sys.executable, "-m", "marimo", "export", "html-wasm", "classic.py", "-o", "classic_site", "--mode", "run",
                "--no-show-code", "--no-sandbox", "-f"], cwd=ROOT, check=True)
print("built ./classic_site — serve it with: python -m http.server -d classic_site 8000")
