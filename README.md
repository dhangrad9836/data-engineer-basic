# Data Engineering Field Guide

A three-page static site that teaches a complete, two-week data engineering project:
take messy daily order exports from a fictional bike shop and turn them into a tested,
incremental, scheduled warehouse with a dashboard published on GitHub Pages.

* **Overview** (`index.html`) — the project brief, architecture, syllabus and two-week schedule
* **Walkthrough** (`walkthrough.html`) — all twelve steps, with checkpoints and copyable code
* **Reference** (`reference.html`) — glossary, SQL patterns, commands, troubleshooting, stretch goals

No build step, no frameworks, no tracking. It is plain HTML, CSS and a small amount of
JavaScript (code copy buttons, checkpoint progress in `localStorage`, sidebar scrollspy).

## Publish on GitHub Pages

```bash
git add -A
git commit -m "docs: data engineering field guide"
git remote add origin git@github.com:<you>/<repo>.git
git push -u origin main
```

Then **Settings → Pages → Source: Deploy from a branch → `main` / `/` (root)**.
The site is served at `https://<you>.github.io/<repo>/`.

## Preview locally

```bash
python3 -m http.server 8000      # then open http://localhost:8000
```

## Repository layout

```
index.html                     overview
walkthrough.html               the twelve steps (generated — see below)
reference.html                 glossary, patterns, errors, next steps
assets/styles.css              all styling
assets/app.js                  copy buttons, progress, scrollspy
scripts/build.py               builds walkthrough.html from content/
content/walkthrough.tpl.html   page shell: header, sidebar, intro, footer
content/steps/*.html           one file per step, concatenated in filename order
content/code/                  the reference implementation of the project
content/code/versions/         earlier versions of files the guide shows evolving
```

## Rebuilding the walkthrough

`walkthrough.html` embeds the reference source files verbatim. Edit the template or a
step file, then:

```bash
python3 scripts/build.py
```

Directives supported in `content/walkthrough.tpl.html` and `content/steps/*.html`:

| Directive | Result |
| --- | --- |
| `{{steps}}` | every file in `content/steps/`, in order |
| `{{code:path}}` | a code block rendered from `content/code/path` |
| `{{code:path\|Caption}}` | the same block with a custom caption |

The build fails loudly on a missing file or an unresolved directive, so a typo in a
path cannot ship silently.

## The project in `content/code/`

A working implementation of the project the guide teaches: Python 3.12, DuckDB,
`requests`, `pytest`. To run it:

```bash
cd content/code
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m src.generate_sources
python -m src.pipeline run
python -m src.export
```

See `content/code/README.md` for the module map.
