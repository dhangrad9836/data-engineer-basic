#!/usr/bin/env python3
"""Build walkthrough.html from content/walkthrough.tpl.html.

The guide's pages are plain static HTML so GitHub Pages can serve them as-is.
Only the walkthrough needs this script, because it embeds the reference source
files verbatim, and hand-escaping a few thousand lines of Python is a good way
to ship a broken page.

    python3 scripts/build.py

Directives understood inside the template:

    {{steps}}              replaced with content/steps/*.html, in filename order
    {{code:path}}          a code figure for the file at content/code/<path>
    {{code:path|Caption}}  same, with a custom caption instead of the path
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "content" / "walkthrough.tpl.html"
STEPS_DIR = ROOT / "content" / "steps"
CODE_DIR = ROOT / "content" / "code"
OUTPUT = ROOT / "walkthrough.html"

CODE_RE = re.compile(r"\{\{code:([^}|]+)(?:\|([^}]*))?\}\}")


def code_figure(relative_path: str, caption: str | None = None) -> str:
    source = CODE_DIR / relative_path.strip()
    if not source.is_file():
        raise SystemExit(f"missing code file: {relative_path}")

    text = source.read_text(encoding="utf-8")
    if text.endswith("\n"):
        text = text[:-1]

    label = html.escape((caption or relative_path).strip())
    body = html.escape(text, quote=False)
    return (
        '<figure class="code">\n'
        f'  <figcaption><span class="dot"></span>{label}'
        '<button class="copy" type="button">Copy</button></figcaption>\n'
        f"  <pre><code>{body}</code></pre>\n"
        "</figure>"
    )


def build() -> None:
    template = TEMPLATE.read_text(encoding="utf-8")

    step_files = sorted(STEPS_DIR.glob("*.html"))
    if not step_files:
        raise SystemExit(f"no step files in {STEPS_DIR}")
    steps = "\n".join(path.read_text(encoding="utf-8") for path in step_files)

    page = template.replace("{{steps}}", steps)
    page = CODE_RE.sub(lambda m: code_figure(m.group(1), m.group(2)), page)

    leftovers = re.findall(r"\{\{[^}]*\}\}", page)
    if leftovers:
        raise SystemExit(f"unresolved directives: {leftovers}")

    OUTPUT.write_text(page, encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}  ({len(page):,} bytes, {len(step_files)} steps)")


if __name__ == "__main__":
    sys.exit(build())
