# Building ideapad.csv from Lenovo PSREF

    python3 tools/ideapad_build/run.py        # lenovo_raw/*.json.gz  →  ideapad.csv
    python3 tools/make_ideapad_html.py        # precision.html        →  ideapad.html

⚠ `run.py` rewrites ideapad.csv. Prices / likely configs / hand edits made in the CSV are carried over by
(series, model, year) for the columns price, price_note, typ, typ_note, repaste*, gpu_mxm*; anything else is regenerated.

- `parse_html.py` — PSREF “Specifications” text (2019+ models) → facts
- `parse_pdf.py`, `pdf_adapt.py` — the older one-page PDF sheets (2015–2019) → the same facts
- `names.py` — product name → tab, line, size, generation, year (Lenovo code rules)
- `build.py` — facts → chips: one per line + generation + size; CPU versions merged when RAM type, slots and drive types match
