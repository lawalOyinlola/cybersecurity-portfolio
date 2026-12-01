#!/usr/bin/env python3
"""Build the lab 2 risk outputs from the register (D-72: the CSV is the source of truth).

Usage:
    python3 tools/build-register.py

Sources: register/risk-register.csv   (edit these, never the outputs)
         register/treatment-plan.csv
         register/ale.md              (the "## Result" table)
         register/asset-inventory.md  (asset IDs and names)
Outputs: dist/heatmap-inherent.svg
         dist/heatmap-residual.svg
         dist/threat-catalogue.md
         dist/vulnerability-list.md
         dist/sigkollect-board-risk-paper-v<VERSION>.pdf

This is the published copy of the script in the private SigKollect workspace, with the paths
changed for this folder. D-numbers refer to that workspace's decision log.

Works out each risk's score, level and appetite check, so nobody types them by hand
(scales.md, "Risk levels and the appetite"). Needs only the Python standard library, plus
Google Chrome for the PDF (D-84): the macOS path by default, or the binary named in the CHROME
environment variable. Without it the paper is skipped. Nothing is downloaded.
"""
import csv
import math
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LAB = ROOT / "register"
SRC = LAB / "risk-register.csv"
PLAN = LAB / "treatment-plan.csv"
ALE = LAB / "ale.md"
ASSETS = LAB / "asset-inventory.md"
DIST = ROOT / "dist"
# Set CHROME to use another Chrome or Chromium binary; without one the paper is skipped.
CHROME = os.environ.get("CHROME", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")

PAPER_VERSION = "1.0"
PAPER_DATE = "1 December 2026"
# D-85: an accepted risk is reviewed at every monthly risk review and re-accepted by the board
# 12 months after acceptance, so no fixed review date can fall before the acceptance itself.

# Appetite thresholds, "Treat if score above" (scales.md; risk appetite, lab 1 doc 4).
THRESHOLDS = {
    "1": ("Customer and merchant data", 4),
    "2": ("Legal and regulatory", 4),
    "3": ("Availability", 6),
    "4": ("Financial loss", 6),
    "5": ("Third parties", 6),
    "6": ("Technology change", 12),
    "7": ("Reputation", 6),
}

# Risk levels (scales.md): upper bound of each band, name, cell colour.
LEVELS = [
    (4, "Low", "#d8ecd3"),
    (9, "Medium", "#fbe8b5"),
    (14, "High", "#f8cfa6"),
    (25, "Critical", "#f2b3ab"),
]


def level(score):
    for top, name, colour in LEVELS:
        if score <= top:
            return name, colour
    raise ValueError(f"score {score} is outside 1 to 25")


def score_1_to_5(row, field):
    """Read one 1-5 score. Fail loudly on anything else, so a bad cell never becomes a bad map."""
    raw = row[field].strip()
    if raw not in {"1", "2", "3", "4", "5"}:
        sys.exit(f"{row['id']}: {field} must be a whole number from 1 to 5, found {raw!r}")
    return int(raw)


# Threat source types: NIST SP 800-30 Rev 1, Appendix D, Table D-2 (D-86). "None" is ours, for a
# risk that is a compliance consequence with no threat source in that sense (R-14, R-16, R-17).
SOURCE_TYPES = ("Adversarial", "Accidental", "Structural", "Environmental", "None")


def threat_sources(row):
    """threat_source holds 'Type: kind', or several joined by ';'. Blank means not yet classified."""
    raw = row.get("threat_source", "").strip()
    out = []
    for part in [p.strip() for p in raw.split(";") if p.strip()]:
        kind_type, _, kind = part.partition(":")
        if kind_type.strip() not in SOURCE_TYPES or not kind.strip():
            sys.exit(f"{row['id']}: threat_source {part!r} must read 'Type: kind', with Type one of "
                     f"{', '.join(SOURCE_TYPES)}")
        out.append((kind_type.strip(), kind.strip()))
    return out


def load():
    risks = []
    with SRC.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            cats = [c.strip() for c in row["category"].split(";") if c.strip()]
            unknown = [c for c in cats if c not in THRESHOLDS]
            if not cats or unknown:
                sys.exit(f"{row['id']}: unknown category {row['category']!r}")
            # When a risk fits two categories, the lower threshold applies (scales.md).
            threshold = min(THRESHOLDS[c][1] for c in cats)
            risk = {"id": row["id"], "title": row["title"], "threshold": threshold,
                    "owner": row["owner"], "treatment": row["treatment"],
                    "threat": row["threat"].strip(), "sources": threat_sources(row),
                    "vulnerability": row["vulnerability"].strip(),
                    "evidence": row["evidence"].strip(),
                    "assets": [a.strip() for a in row["assets"].split(";") if a.strip()]}
            for stage, lf, imf in (("inherent", "likelihood", "impact"),
                                   ("residual", "residual_likelihood", "residual_impact")):
                lik, imp = score_1_to_5(row, lf), score_1_to_5(row, imf)
                score = lik * imp
                risk[stage] = {"l": lik, "i": imp, "score": score, "level": level(score)[0],
                               "within": score <= threshold}
            risks.append(risk)
    if not risks:
        sys.exit(f"no risks found in {SRC}")
    return risks


def load_plan():
    """Treatment actions by ID. An action may name several dates (TR-03); the last one counts.
    A due field with no date that parses stops the build."""
    actions = {}
    date = r"\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|November|December) \d{4}"
    with PLAN.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            found = re.findall(date, row["due"])
            if not found:
                sys.exit(f"{row['id']}: due must hold a date like '31 December 2026', found {row['due']!r}")
            due = max(datetime.strptime(d, "%d %B %Y") for d in found)
            actions[row["id"]] = {"owner": row["owner"], "due": due, "option": row["option"]}
    return actions


def actions_of(risk, plan):
    """The TR-xx IDs in a register row's treatment column, each checked against the plan."""
    ids = re.findall(r"TR-\d+", risk["treatment"])
    missing = [i for i in ids if i not in plan]
    if missing:
        sys.exit(f"{risk['id']}: treatment names {missing}, which are not in {PLAN.name}")
    return ids


def load_ale():
    """Rows of the "## Result" table in ale.md, so the paper never copies the figures by hand."""
    text = ALE.read_text(encoding="utf-8")
    section = text.split("## Result", 1)
    if len(section) != 2:
        sys.exit(f"{ALE.name}: no '## Result' section")
    rows = []
    for line in section[1].splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if not re.fullmatch(r"R-\d+", cells[0]):
            continue
        if len(cells) != 6:
            sys.exit(f"{ALE.name}: Result row {cells[0]} has {len(cells)} cells, expected 6")
        rows.append(cells)
    if not rows:
        sys.exit(f"{ALE.name}: the Result table has no risk rows")
    return rows


def load_assets():
    """Asset ID -> name, from the tables in asset-inventory.md (first two columns of each row)."""
    names = {}
    for line in ASSETS.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and re.fullmatch(r"[A-Z]{1,2}-\d{2}", cells[0]):
            names[cells[0]] = cells[1]
    if not names:
        sys.exit(f"{ASSETS.name}: no asset rows found")
    return names


def check_assets(risks, names):
    """Every risk names at least one asset, and every asset it names exists (asset inventory rule)."""
    for r in risks:
        if not r["assets"]:
            sys.exit(f"{r['id']}: names no asset. A risk with no asset is not allowed")
        missing = [a for a in r["assets"] if a not in names]
        if missing:
            sys.exit(f"{r['id']}: assets {missing} are not in {ASSETS.name}")


# --- Markdown views (D-86) -------------------------------------------------------------------

def cell(text):
    """Make text safe for one Markdown table cell: a '|' would end the cell, a newline the row."""
    return " ".join(str(text).split()).replace("|", "\\|")


VIEW_HEAD = ("> Built by `tools/build-register.py` from `risk-register.csv` and `asset-inventory.md`.\n"
             "> Do not edit this file; change the register and rebuild.\n\n"
             "**SigKollect is fictional.** This document is part of a lab.\n")


def threat_catalogue(risks, names):
    """Risks grouped by threat source type and kind (NIST SP 800-30 Rev 1, Table D-2)."""
    groups = {}
    for r in risks:
        for src in r["sources"] or [("Not yet classified", "fill threat_source in the register")]:
            groups.setdefault(src, []).append(r)
    order = {t: n for n, t in enumerate(SOURCE_TYPES + ("Not yet classified",))}
    rows = []
    for (kind_type, kind), rs in sorted(groups.items(), key=lambda g: (order[g[0][0]], g[0][1])):
        assets = sorted({a for r in rs for a in r["assets"]})
        rows.append(f"| {cell(kind_type)} | {cell(kind)} | "
                    f"{cell('; '.join(r['id'] + ' ' + r['threat'] for r in rs))} | "
                    f"{cell('; '.join(f'{a} {names[a]}' for a in assets))} |")
    unclassified = [r["id"] for r in risks if not r["sources"]]
    note = (f"\n**Not finished:** {len(unclassified)} risks have no `threat_source` yet "
            f"({', '.join(unclassified)}).\n" if unclassified else "")
    return ("# SigKollect threat catalogue\n\n" + VIEW_HEAD +
            "\nThreat sources follow the taxonomy in NIST SP 800-30 Rev 1, Appendix D, Table D-2: "
            "adversarial, accidental, structural and environmental. *None* marks a compliance or business "
            "consequence with no threat source in that sense. One risk can have more than one source. "
            "The vulnerability each threat uses is in `vulnerability-list.md`.\n" + note +
            "\n| Source type | Source | Risks, with the threat as the register words it | Assets at risk |\n"
            "|---|---|---|---|\n" + "\n".join(rows) + "\n")


def vulnerability_list(risks, names, plan):
    """One row per risk: the weakness, the evidence that it is real, and the actions that close it."""
    rows = []
    for r in risks:
        rows.append(f"| {r['id']} | {cell(r['vulnerability'])} | "
                    f"{cell('; '.join(f'{a} {names[a]}' for a in r['assets']))} | {cell(r['evidence'])} | "
                    f"{cell(', '.join(actions_of(r, plan)))} |")
    return ("# SigKollect vulnerability list\n\n" + VIEW_HEAD +
            f"\n{len(risks)} vulnerabilities, one for each risk. Evidence names the event in the brief "
            "(E-1 to E-5), the gap analysis row, or the published lab that shows the weakness and its "
            "control. Treatment actions are in `treatment-plan.csv`.\n\n"
            "| Risk | Vulnerability | Assets | Evidence | Treated by |\n|---|---|---|---|---|\n"
            + "\n".join(rows) + "\n")


# --- heat maps -----------------------------------------------------------------------------

CELL_W, CELL_H = 150, 118
LEFT = 120
CHIP_W, CHIP_H, CHIP_GAP = 60, 24, 6
FONT = "font-family='Helvetica, Arial, sans-serif'"


def chip(x, y, risk, stage):
    """One risk ID. Filled dark = above its appetite threshold; outlined = within."""
    s = risk[stage]
    above = not s["within"]
    fill, stroke, text = ("#3b2a26", "#3b2a26", "#ffffff") if above else ("#ffffff", "#3b2a26", "#3b2a26")
    tip = (f"{risk['id']} {risk['title']}: {s['l']} x {s['i']} = {s['score']} ({s['level']}), "
           f"threshold {risk['threshold']}, {'above' if above else 'within'} appetite")
    return (f"<g><title>{escape(tip)}</title>"
            f"<rect x='{x}' y='{y}' width='{CHIP_W}' height='{CHIP_H}' rx='12' fill='{fill}' "
            f"stroke='{stroke}' stroke-width='1.5'/>"
            f"<text x='{x + CHIP_W / 2}' y='{y + 16.5}' text-anchor='middle' {FONT} font-size='13' "
            f"font-weight='700' fill='{text}'>{escape(risk['id'])}</text></g>")


def heatmap(risks, stage, heading, compact=False):
    """A 5 x 5 grid. compact=True drops the title and legend, for the board paper."""
    top = 20 if compact else 120
    # Every chip stays inside its cell: the cells grow to fit the fullest one, two chips a row.
    fullest = max(sum(1 for r in risks if (r[stage]["l"], r[stage]["i"]) == (lik, imp))
                  for lik in range(1, 6) for imp in range(1, 6))
    cell_h = max(CELL_H, 26 + math.ceil(fullest / 2) * (CHIP_H + 4) + 6)
    width = LEFT + 5 * CELL_W + 40
    height = top + 5 * cell_h + (70 if compact else 180)
    out = [f"<svg xmlns='http://www.w3.org/2000/svg' width='{width}' height='{height}' "
           f"viewBox='0 0 {width} {height}' role='img' aria-label='{escape(heading)}'>",
           f"<rect width='100%' height='100%' fill='#fbfaf7'/>"]
    if not compact:
        within = sum(r[stage]["within"] for r in risks)
        out.append(f"<text x='{LEFT}' y='48' {FONT} font-size='26' font-weight='700' "
                   f"fill='#1f1a17'>{escape(heading)}</text>")
        out.append(f"<text x='{LEFT}' y='80' {FONT} font-size='15' fill='#4a413c'>"
                   f"{len(risks)} risks: {within} within appetite, {len(risks) - within} above. "
                   f"SigKollect is fictional.</text>")

    # Cells: impact runs left to right, likelihood bottom to top.
    for lik in range(1, 6):
        for imp in range(1, 6):
            x, y = LEFT + (imp - 1) * CELL_W, top + (5 - lik) * cell_h
            out.append(f"<rect x='{x}' y='{y}' width='{CELL_W}' height='{cell_h}' "
                       f"fill='{level(lik * imp)[1]}' stroke='#fbfaf7' stroke-width='3'/>")
            out.append(f"<text x='{x + CELL_W - 8}' y='{y + 18}' text-anchor='end' {FONT} "
                       f"font-size='12' fill='#7a6e66'>{lik * imp}</text>")
            here = sorted((r for r in risks if r[stage]["l"] == lik and r[stage]["i"] == imp),
                          key=lambda r: r["id"])
            for n, risk in enumerate(here):
                col, row = n % 2, n // 2
                cx = x + 10 + col * (CHIP_W + CHIP_GAP)
                cy = y + 26 + row * (CHIP_H + 4)
                out.append(chip(cx, cy, risk, stage))

    # Axes.
    for n in range(1, 6):
        out.append(f"<text x='{LEFT + (n - 0.5) * CELL_W}' y='{top + 5 * cell_h + 24}' "
                   f"text-anchor='middle' {FONT} font-size='15' fill='#1f1a17'>{n}</text>")
        out.append(f"<text x='{LEFT - 18}' y='{top + (5 - n + 0.5) * cell_h + 5}' "
                   f"text-anchor='middle' {FONT} font-size='15' fill='#1f1a17'>{n}</text>")
    out.append(f"<text x='{LEFT + 2.5 * CELL_W}' y='{top + 5 * cell_h + 52}' text-anchor='middle' "
               f"{FONT} font-size='16' font-weight='700' fill='#1f1a17'>Impact</text>")
    mid_y = top + 2.5 * cell_h
    out.append(f"<text x='{LEFT - 62}' y='{mid_y}' text-anchor='middle' {FONT} font-size='16' "
               f"font-weight='700' fill='#1f1a17' transform='rotate(-90 {LEFT - 62} {mid_y})'>"
               f"Likelihood</text>")

    if not compact:
        ly = top + 5 * cell_h + 84
        x = LEFT
        for _, name, colour in LEVELS:
            out.append(f"<rect x='{x}' y='{ly}' width='18' height='18' fill='{colour}'/>"
                       f"<text x='{x + 26}' y='{ly + 14}' {FONT} font-size='14' fill='#1f1a17'>{name}</text>")
            x += 110
        x, ly = LEFT, ly + 32
        for within, label in ((False, "Above appetite"), (True, "Within appetite")):
            sample = {"id": "R-xx", "title": "", "threshold": 0,
                      stage: {"l": 0, "i": 0, "score": 0, "level": "", "within": within}}
            out.append(chip(x, ly - 3, sample, stage))
            out.append(f"<text x='{x + CHIP_W + 8}' y='{ly + 14}' {FONT} font-size='14' "
                       f"fill='#1f1a17'>{label}</text>")
            x += CHIP_W + 150
        out.append(f"<text x='{LEFT}' y='{ly + 46}' {FONT} font-size='13' fill='#4a413c'>"
                   f"Cell colour is the risk level. Appetite is per category, so each risk is marked "
                   f"against its own threshold.</text>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


# --- board paper (D-84) ----------------------------------------------------------------------

CSS = """
@page { size: A4; margin: 20mm 18mm 18mm 18mm;
  @top-right { content: "Fictional company, lab exercise"; font: 7.5pt Helvetica, Arial, sans-serif; color: #b3362c; letter-spacing: .08em; text-transform: uppercase; }
  @bottom-left { content: "SigKollect \\00B7  Board risk paper v""" + PAPER_VERSION + """"; font: 7.5pt Helvetica, Arial, sans-serif; color: #6b6a5e; }
  @bottom-right { content: "Page " counter(page) " of " counter(pages); font: 7.5pt Helvetica, Arial, sans-serif; color: #6b6a5e; } }
* { box-sizing: border-box; }
html { -webkit-print-color-adjust: exact; print-color-adjust: exact; }
body { font: 9.5pt/1.5 "Helvetica Neue", Helvetica, Arial, sans-serif; color: #1d2b24; margin: 0; }
h1, h2 { font-family: "Iowan Old Style", Georgia, "Times New Roman", serif; line-height: 1.2; break-after: avoid; }
h1 { font-size: 21pt; margin: 0 0 2mm; }
h2 { font-size: 13pt; margin: 6mm 0 2.5mm; padding-bottom: 1.5mm; border-bottom: 1.5px solid #1d2b24; }
p { margin: 0 0 2.5mm; } ol, ul { margin: 0 0 3mm; padding-left: 6mm; } li { margin-bottom: 1.2mm; }
.kicker { font: 700 8pt SFMono-Regular, Menlo, monospace; letter-spacing: .22em; color: #b3362c; text-transform: uppercase; }
.meta td { border: 0; padding: .8mm 3mm .8mm 0; } .meta td:first-child { color: #6b6a5e; width: 38mm; }
.notice { border-left: 3px solid #b3362c; background: #f7f3ea; padding: 2mm 4mm; margin: 4mm 0; }
.figures { display: flex; gap: 4mm; margin: 3mm 0 4mm; }
.figures div { flex: 1; background: #f1ebdd; padding: 3mm; }
.figures b { display: block; font: 700 18pt "Iowan Old Style", Georgia, serif; }
table { width: 100%; border-collapse: collapse; font-size: 8.3pt; line-height: 1.35; margin: 0 0 3mm; }
thead { display: table-header-group; } tr { break-inside: avoid; }
th { background: #1d2b24; color: #f1ebdd; text-align: left; font-weight: 600; padding: 1.5mm 2mm; }
td { border-bottom: 1px solid #d6cdb8; padding: 1.5mm 2mm; vertical-align: top; }
td.n { white-space: nowrap; }
.page { break-before: page; }
figure { margin: 0 0 3mm; break-inside: avoid; }
figure svg { display: block; width: 100%; height: auto; max-height: 108mm; }
figcaption { font-size: 8pt; color: #6b6a5e; margin-top: 1mm; }
.key { font-size: 8pt; color: #3d4a42; }
.key span { display: inline-block; width: 3.2mm; height: 3.2mm; vertical-align: -.5mm; margin: 0 1mm 0 3mm; }
.sign td { height: 8mm; vertical-align: bottom; }
"""


def board_paper(risks, plan, ale):
    above = [r for r in risks if not r["residual"]["within"]]
    within = [r for r in risks if r["residual"]["within"]]
    inherent_within = sum(r["inherent"]["within"] for r in risks)
    n_actions = len(plan)
    last_due = max(a["due"] for a in plan.values()).strftime("%-d %B %Y")
    insured = sorted(r["id"] for r in risks if "TR-23" in actions_of(r, plan))

    def ids(rs):
        return ", ".join(r["id"] for r in rs)

    accept_rows = []
    for r in above:
        acts = actions_of(r, plan)
        done_by = max(plan[a]["due"] for a in acts).strftime("%-d %B %Y")
        s, i = r["residual"], r["inherent"]
        accept_rows.append(
            f"<tr><td class='n'>{escape(r['id'])}</td><td>{escape(r['title'])}</td>"
            f"<td>{escape(r['owner'])}</td>"
            f"<td class='n'>{i['score']} &rarr; {s['l']} &times; {s['i']} = <b>{s['score']}</b></td>"
            f"<td class='n'>{r['threshold']}</td><td>{escape(', '.join(acts))}</td>"
            f"<td class='n'>{done_by}</td></tr>")

    ale_rows = "".join(
        "<tr>" + "".join(f"<td{' class=n' if k < 5 else ''}>{escape(c)}</td>" for k, c in enumerate(row))
        + "</tr>" for row in ale)

    # The comparison is worked out from the Result rows, so it cannot disagree with them.
    def dollars(cell):
        if not re.fullmatch(r"\$[\d,]+", cell):
            sys.exit(f"{ALE.name}: expected a dollar amount like $1,230, got {cell!r}")
        return int(cell[1:].replace(",", ""))

    lines = []
    for rid, _, _, drop, cost, _ in ale:
        drop_n, cost_n = dollars(drop), dollars(cost)
        if drop_n > cost_n:
            lines.append(f"For {rid}, {cost} a year removes {drop} of expected loss a year, "
                         f"about {drop_n / cost_n:.0f} times its cost.")
        else:
            lines.append(f"For {rid}, {cost} a year removes only {drop} of expected loss a year, "
                         f"so it does not pay for itself on this risk alone.")
    ale_text = escape(" ".join(lines))

    key = "".join(f"<span style='background:{c}'></span>{n}" for _, n, c in LEVELS)
    key += ("<span style='background:#3b2a26;border-radius:2mm;width:6mm'></span>above its appetite"
            "<span style='border:1px solid #3b2a26;border-radius:2mm;width:6mm'></span>within")

    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>SigKollect board risk paper v{PAPER_VERSION}</title><style>{CSS}</style></head><body>

<div class="kicker">SigKollect Limited &middot; Board of Directors</div>
<h1>Information security risks: treatment and acceptance</h1>
<table class="meta">
<tr><td>Date</td><td>{PAPER_DATE} &middot; version {PAPER_VERSION}</td></tr>
<tr><td>Status</td><td>Draft. The security steering committee reviews it before it goes to the board (RACI rows 5 and 18)</td></tr>
<tr><td>Presented by</td><td>The CEO, covering the security lead role until one is appointed (target 30 April 2027)</td></tr>
<tr><td>Prepared by</td><td>Lawal Oyinlola, IAM &#8515;AWA&#8515; Ltd (external consultant)</td></tr>
<tr><td>Source</td><td>The risk register, treatment plan and ALE worksheet, lab 2. Built from them; not typed by hand</td></tr>
</table>

<div class="notice"><b>SigKollect is fictional.</b> This paper is a lab exercise. Every person, figure
and incident in it is invented or assumed. It is not legal or insurance advice, and it does not claim
that SigKollect complies with any law or standard.</div>

<h2>Decisions asked of the board</h2>
<ol>
<li><b>Approve the treatment plan:</b> {n_actions} actions, each with an owner, a date and a test that
proves it works. The last is due on {last_due}.</li>
<li><b>Agree to accept {len(above)} residual risks above the appetite</b> ({ids(above)}), each once its
treatment passes its test. Only the board may accept a risk above the appetite (RACI row 5). Each is
reviewed at every monthly risk review and comes back to the board for re-acceptance 12 months after
it is accepted.</li>
<li><b>Approve buying cyber insurance</b> (TR-23) that pays the notification, investigation and legal
costs of a data breach. It covers {len(insured)} risks ({", ".join(insured)}). It moves money, not
risk: no score changes.</li>
</ol>
<h2>Board decision record</h2>
<table class="sign"><thead><tr><th>Decision</th><th>Approved / refused</th><th>Board chair</th><th>Date</th></tr></thead>
<tbody><tr><td>1. Treatment plan</td><td></td><td></td><td></td></tr>
<tr><td>2. Accept the residual risks listed</td><td></td><td></td><td></td></tr>
<tr><td>3. Cyber insurance</td><td></td><td></td><td></td></tr></tbody></table>

<div class="figures">
<div><b>{len(risks)}</b>risks in the register</div>
<div><b>{inherent_within} &rarr; {len(within)}</b>within the appetite, today and after treatment</div>
<div><b>{len(above)}</b>for the board to accept</div>
</div>

<h2>Why some risks stay above the appetite</h2>
<p>Most residual risks above the appetite involve customer data or the law, where the threshold is 4.
Treatment makes these events rarer, but it does not make one event smaller: the data held is the same.
A risk with impact 5 scores at least 5 even at the lowest likelihood, so likelihood controls alone
cannot bring it within the appetite. Bringing these down further would need SigKollect to hold or
reach less data, for example by separating Checkout from identity and bank data. That is a larger
project, held for a later decision.</p>

<div class="page"></div>
<h2>Before and after treatment</h2>
<p class="key">Cell colour: {key}. Appetite is set per category, so each risk is marked against its own threshold.</p>
<figure>{heatmap(risks, "inherent", "Risks today (inherent)", compact=True)}
<figcaption>Today: {inherent_within} of {len(risks)} risks within the appetite.</figcaption></figure>
<figure>{heatmap(risks, "residual", "Risks after treatment (residual)", compact=True)}
<figcaption>After treatment, if every action passes its test: {len(within)} within the appetite
({ids(within)}).</figcaption></figure>

<div class="page"></div>
<h2>Risks for the board to accept</h2>
<p>Score today &rarr; score after treatment (likelihood &times; impact), against the threshold of the
risk's category. The board accepts each once its last action is done and its test passes.</p>
<table><thead><tr><th>Risk</th><th>Scenario</th><th>Owner</th><th>Score</th><th>Threshold</th>
<th>Actions</th><th>Done by</th></tr></thead><tbody>{''.join(accept_rows)}</tbody></table>

<h2>What the money says (ALE)</h2>
<p>Annualised loss expectancy: the loss from one event times how often it is expected in a year.
Every input is an assumption, written down and numbered in the ALE worksheet.</p>
<table><thead><tr><th>Risk</th><th>ALE today</th><th>ALE after</th><th>Yearly drop</th>
<th>Yearly cost</th><th>Worth it on this risk alone?</th></tr></thead><tbody>{ale_rows}</tbody></table>
<p>{ale_text}</p>

</body></html>"""


def build_pdf(html_text, name):
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / f"{name}.html"
        src.write_text(html_text, encoding="utf-8")
        pdf = DIST / f"{name}.pdf"
        subprocess.run([CHROME, "--headless", "--disable-gpu", "--no-pdf-header-footer",
                        f"--user-data-dir={tmp}/chrome", f"--print-to-pdf={pdf}", src.as_uri()],
                       check=True, capture_output=True)
    return pdf


def main():
    risks = load()
    plan = load_plan()
    for r in risks:
        actions_of(r, plan)  # every action a risk names must exist in the plan
    ale = load_ale()
    names = load_assets()
    check_assets(risks, names)
    DIST.mkdir(exist_ok=True)
    for name, text in (("threat-catalogue.md", threat_catalogue(risks, names)),
                       ("vulnerability-list.md", vulnerability_list(risks, names, plan))):
        (DIST / name).write_text(text, encoding="utf-8")
        print(f"wrote {(DIST / name).relative_to(ROOT)}")
    for stage, heading in (("inherent", "SigKollect risks today (inherent)"),
                           ("residual", "SigKollect risks after treatment (residual)")):
        path = DIST / f"heatmap-{stage}.svg"
        path.write_text(heatmap(risks, stage, heading), encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")
    if Path(CHROME).exists():
        pdf = build_pdf(board_paper(risks, plan, ale), f"sigkollect-board-risk-paper-v{PAPER_VERSION}")
        print(f"wrote {pdf.relative_to(ROOT)}")
    else:
        print(f"skipped the board paper: no Chrome at {CHROME} (set CHROME to its path)")
    for r in risks:
        i, s = r["inherent"], r["residual"]
        print(f"{r['id']}  {i['l']}x{i['i']}={i['score']:>2} {i['level']:<8} -> "
              f"{s['l']}x{s['i']}={s['score']:>2} {s['level']:<8} threshold {r['threshold']:>2}  "
              f"{'within' if s['within'] else 'ABOVE'}")


if __name__ == "__main__":
    main()
