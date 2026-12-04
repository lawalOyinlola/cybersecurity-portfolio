#!/usr/bin/env python3
"""Quarterly access review: role owners confirm or remove each role holder.

SigKollect is fictional. Lab 3, milestone 1 (D-99). Two steps:

    python3 tools/access-review.py prepare   # one CSV sheet per role owner, from Keycloak
    (each owner fills in decision, reason, reviewer_id and review_date by hand)
    python3 tools/access-review.py check     # completeness check and evidence summary

prepare also writes manifest.csv: every row it put on a sheet. Owners do not
edit it. check compares the sheets with it, so a row deleted, added, copied or
moved to another sheet makes the review incomplete.

A "remove" does not touch Keycloak. The summary lists the HR file edits it
needs; once HR makes them, the JML script removes the role. The HR file stays
the only source of truth (D-99, option A).

It reads with the sigkollect-reports service account (D-98). Standard library
only. Run from lab3-iam/.
"""
import argparse
import csv
import datetime as dt
import importlib.util
import re
import sys
from collections import Counter
from pathlib import Path

from jml import (BASE_URL, ENV_FILE, HR_FILE, ROOT, Keycloak, catalogue_roles, check_base_url,
                 csv_safe, load_hr, read_env)

REVIEWS = ROOT / "reviews"
SHEET_COLUMNS = ["role_id", "privileged", "employee_id", "name", "team", "job_title",
                 "manager_id", "last_sign_in", "self_review", "decision", "reason",
                 "reviewer_id", "review_date"]
# Who each owner title in the catalogue is, by job title in the HR file.
OWNER_TITLES = {"CEO": "Chief Executive Officer", "CTO": "Chief Technology Officer",
                "CFO": "Chief Financial Officer"}
SKIPPED_ROLES = {"ROLE-BASE"}  # granted by employment itself; the JML run checks it
MANIFEST = "manifest.csv"
MANIFEST_COLUMNS = ["sheet", "role_id", "employee_id", "name"]


def row_key(sheet, row):
    """Who holds which role on which sheet: the identity of one review row."""
    return (sheet, row["role_id"], row["employee_id"], row["name"])


def catalogue():
    """The role catalogue, read by the same parser that builds the realm file."""
    spec = importlib.util.spec_from_file_location("build_realm", ROOT / "tools" / "build-realm.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return {r["role_id"]: r for r in module.load_roles()}


def quarter(day):
    return f"{day.year}-Q{(day.month - 1) // 3 + 1}"


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def owner_ids(roles, hr):
    """Map each owner title to the employee_ids who hold that job today."""
    by_title = {}
    for eid, row in hr.items():
        by_title.setdefault(row["job_title"], set()).add(eid)
    return {title: by_title.get(OWNER_TITLES.get(title, title), set())
            for title in {r["owner"] for r in roles.values()}}


def prepare(args):
    secret = read_env(ENV_FILE).get("KC_REPORTS_CLIENT_SECRET", "")
    kc = Keycloak(BASE_URL, secret, client_id="sigkollect-reports")
    roles = catalogue()
    hr, problems, _ = load_hr(HR_FILE, known_roles=catalogue_roles())
    if problems:
        print(f"  WARNING  {len(problems)} HR row(s) failed validation; run tools/jml.py to see them.")
    owners = owner_ids(roles, hr)

    logins = {}
    first = 0
    while True:
        page, _ = kc.call("GET", f"/events?type=LOGIN&first={first}&max=100")
        for e in page:
            if e.get("userId"):
                logins[e["userId"]] = max(logins.get(e["userId"], 0), e["time"])
        if len(page) < 100:
            break
        first += 100

    sheets, disabled = {}, 0
    for u in kc.users():
        if u["username"].startswith("service-account-"):
            continue
        if not u["enabled"]:
            disabled += 1  # a disabled account cannot use its roles
            continue
        eid = (u.get("attributes") or {}).get("employee_id", [""])[0]
        person = hr.get(eid, {})
        held = [r["name"] for r in kc.user_roles(u["id"])]
        for role_id in held:
            if role_id not in roles or role_id in SKIPPED_ROLES:
                continue
            role = roles[role_id]
            last = logins.get(u["id"])
            # Names and HR text are made inert before they reach the sheet and
            # the manifest, so both hold the same value.
            sheets.setdefault(role["owner"], []).append({k: csv_safe(v) for k, v in {
                "role_id": role_id,
                "privileged": role["privileged"],
                "employee_id": eid or "(none)",
                "name": f"{u.get('firstName', '')} {u.get('lastName', '')}".strip(),
                "team": person.get("team", ""),
                "job_title": person.get("job_title", ""),
                "manager_id": person.get("manager_id", ""),
                # Keycloak's times are UTC; so is the date, whatever the laptop's zone.
                "last_sign_in": (dt.datetime.fromtimestamp(last / 1000, dt.timezone.utc).date().isoformat()
                                 if last else "none on record"),
                # An owner cannot confirm their own access. Their line manager
                # reviews that row instead.
                "self_review": "yes" if eid in owners.get(role["owner"], set()) else "no",
                "decision": "", "reason": "", "reviewer_id": "", "review_date": "",
            }.items()})

    folder = REVIEWS / quarter(args.today)
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder / MANIFEST
    if manifest.exists() and not args.force:
        print(f"  KEPT     {manifest.relative_to(ROOT)} (exists; --force rebuilds it)")
    else:
        entries = sorted(row_key(f"{slug(owner)}.csv", r) for owner, rows in sheets.items() for r in rows)
        with manifest.open("w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(MANIFEST_COLUMNS)
            w.writerows(entries)
        print(f"  WROTE    {manifest.relative_to(ROOT)}: {len(entries)} row(s) under review")
    if args.force:
        # A sheet for an owner with no rows this time would fail check as rows
        # outside the manifest. Archive it rather than delete it: it may hold answers.
        current = {f"{slug(owner)}.csv" for owner in sheets} | {MANIFEST}
        stale = [p for p in folder.glob("*.csv") if p.name not in current]
        if stale:
            archive = folder / "archive"
            archive.mkdir(exist_ok=True)
            stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            for p in stale:
                p.rename(archive / f"{p.stem}-{stamp}.csv")
                print(f"  ARCHIVED {p.relative_to(ROOT)} (no rows for this owner now)")
    for owner, rows in sorted(sheets.items()):
        path = folder / f"{slug(owner)}.csv"
        if path.exists() and not args.force:
            print(f"  KEPT     {path.relative_to(ROOT)} (exists; --force rebuilds it and loses answers)")
            continue
        rows.sort(key=lambda r: (r["role_id"], r["name"]))
        with path.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
            w.writeheader()
            w.writerows(rows)
        selfs = sum(r["self_review"] == "yes" for r in rows)
        note = f", {selfs} self-review row(s) for the owner's manager" if selfs else ""
        print(f"  WROTE    {path.relative_to(ROOT)}: {len(rows)} row(s){note}")
    print(f"\n  {disabled} disabled account(s) left out. {', '.join(sorted(SKIPPED_ROLES))} "
          "is not reviewed here: employment grants it.")


def check(args):
    folder = REVIEWS / quarter(args.today)
    sheets = sorted(p for p in folder.glob("*.csv") if p.name != MANIFEST)
    if not sheets:
        sys.exit(f"No sheets in {folder.relative_to(ROOT)}. Run prepare first.")
    manifest = folder / MANIFEST
    if not manifest.exists():
        sys.exit(f"No {MANIFEST} in {folder.relative_to(ROOT)}. Run prepare first: without it, "
                 "a deleted row cannot be told from a row that was never there.")
    with manifest.open(newline="", encoding="utf-8") as f:
        expected = Counter(tuple(r[c] for c in MANIFEST_COLUMNS) for r in csv.DictReader(f))
    seen = Counter()
    hr, _, rejected = load_hr(HR_FILE, known_roles=catalogue_roles())
    roles = catalogue()
    owners = owner_ids(roles, hr)

    problems, removals, total, kept = [], [], 0, 0
    for path in sheets:
        with path.open(newline="", encoding="utf-8") as f:
            for n, row in enumerate(csv.DictReader(f), start=2):
                total += 1
                seen[row_key(path.name, row)] += 1
                where = f"{path.name}:{n} {row['employee_id']} {row['role_id']}"
                decision = row["decision"].strip().lower()
                reviewer = row["reviewer_id"].strip()
                if decision not in ("keep", "remove"):
                    problems.append(f"{where}: decision must be keep or remove")
                    continue
                if not reviewer or reviewer not in hr:
                    problems.append(f"{where}: reviewer_id must be an employee_id in the HR file")
                # The sheet is editable, so its privileged and self_review
                # columns are for the reader only. The rules come from the
                # catalogue and the HR file, which the owner cannot change.
                role = roles.get(row["role_id"])
                if role is None:
                    problems.append(f"{where}: role_id is not in the catalogue")
                    continue
                subject = row["employee_id"]
                owner_ids_now = owners.get(role["owner"], set())
                if subject in hr and reviewer == subject:
                    problems.append(f"{where}: nobody may review their own access")
                elif subject in hr and subject in owner_ids_now:
                    manager = hr[subject]["manager_id"]
                    if reviewer != manager:
                        problems.append(f"{where}: owner's own row; reviewer must be their manager {manager}")
                elif reviewer and reviewer not in owner_ids_now:
                    # Rows with no HR subject (orphans) still need the role owner.
                    problems.append(f"{where}: reviewer is not the role owner ({role['owner']})")
                try:
                    dt.date.fromisoformat(row["review_date"].strip())
                except ValueError:
                    problems.append(f"{where}: review_date must be YYYY-MM-DD")
                # A bare "keep" on a privileged role is the rubber stamp the
                # review exists to prevent: the owner must say why.
                if not row["reason"].strip() and (decision == "remove" or role["privileged"] == "yes"):
                    problems.append(f"{where}: a reason is required for every remove and for keep on a privileged role")
                if decision == "remove":
                    removals.append(row)
                else:
                    kept += 1

    # The sheets must hold exactly the rows prepare wrote: no row dropped, none
    # added, none copied, none moved to another owner's sheet.
    for key in sorted(expected - seen):
        problems.append(f"{key[0]}: row missing for {key[2]} {key[1]} ({key[3]})")
    for key in sorted(seen - expected):
        problems.append(f"{key[0]}: row not in the manifest, or copied: {key[2]} {key[1]} ({key[3]})")

    out = folder / "summary.md"
    lines = [f"# Access review {quarter(args.today)}: summary", "",
             "**SigKollect is fictional.** Generated by `tools/access-review.py check`.", "",
             f"- Sheets: {len(sheets)}. Rows: {total}. Kept: {kept}. To remove: {len(removals)}.",
             f"- Problems: {len(problems)}. "
             + ("The review is **not complete**." if problems else "The review is complete."), ""]
    # Only an account linked to a row in the HR file can be fixed through it.
    # Any other account (no employee_id, or one HR does not list) is outside
    # the JML script's reach and goes to a person.
    hr_fix = [r for r in removals if r["employee_id"] in rejected]
    outside = [r for r in removals if r["employee_id"] not in hr and r["employee_id"] not in rejected]
    removals = [r for r in removals if r["employee_id"] in hr]
    if outside:
        # No HR row means the JML script will never touch this account. A
        # person disables it in the console, and the admin log records who.
        lines += ["## Accounts outside the HR file: disable by hand", "",
                  "| Account | Role | Reviewer | Reason |", "|---|---|---|---|"]
        lines += [f"| {r['name']} | {r['role_id']} | {r['reviewer_id']} | {r['reason']} |" for r in outside]
        lines.append("")
    if hr_fix:
        # The person exists, but their HR row failed validation, so the JML
        # script will not act on it until HR fixes the row.
        lines += ["## HR rows to fix, then edit", "",
                  "Fix the row so it passes validation, then remove the role from its `roles` cell.", "",
                  "| Employee | Role | Reviewer | Reason |", "|---|---|---|---|"]
        lines += [f"| {r['employee_id']} {r['name']} | {r['role_id']} | {r['reviewer_id']} | {r['reason']} |"
                  for r in hr_fix]
        lines.append("")
    if removals:
        lines += ["## HR file edits needed", "",
                  "Remove each role from the person's `roles` cell, then run `tools/jml.py --apply`.", "",
                  "| Employee | Role | Reviewer | Reason |", "|---|---|---|---|"]
        lines += [f"| {r['employee_id']} {r['name']} | {r['role_id']} | {r['reviewer_id']} | {r['reason']} |"
                  for r in removals]
        lines.append("")
    if problems:
        lines += ["## Problems to fix", ""] + [f"- {p}" for p in problems] + [""]
    out.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"Written to {out.relative_to(ROOT)}")
    sys.exit(1 if problems else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=["prepare", "check"])
    parser.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    parser.add_argument("--force", action="store_true", help="prepare: overwrite existing sheets")
    args = parser.parse_args()
    check_base_url(BASE_URL)
    prepare(args) if args.step == "prepare" else check(args)


if __name__ == "__main__":
    main()
