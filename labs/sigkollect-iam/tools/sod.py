"""Segregation of duties: the conflict matrix and its exceptions (D-104, D-105).

SigKollect is fictional. Lab 3, milestone 2. Shared by jml.py (which refuses to
grant a role that completes a conflicting pair) and sod-check.py (which reports
pairs already held). Standard library only.

    sod-matrix.csv      rule_id, role_a, role_b, checked_in, risk_id, why
    sod-exceptions.csv  exception_id, rule_id, employee_id, reason,
                        compensating_control, appetite, approved_by,
                        approval_ref, approved_on, expires_on
"""
import csv
import datetime as dt
import importlib.util

from jml import ROOT

MATRIX_FILE = ROOT / "sod-matrix.csv"
EXCEPTIONS_FILE = ROOT / "sod-exceptions.csv"
MAX_EXCEPTION_DAYS = 90  # one access review cycle (D-106): every exception comes back to a person


def _review_module():
    """access-review.py holds the catalogue reader and the owner lookup; reuse them."""
    spec = importlib.util.spec_from_file_location("access_review", ROOT / "tools" / "access-review.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load_rules():
    """The pairs Keycloak can see. A row checked elsewhere (GitHub) is a note, not a rule."""
    with MATRIX_FILE.open(newline="", encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["checked_in"].strip() == "keycloak"]


def load_exceptions(rules, hr, today):
    """Return the exceptions in force today, keyed by (employee_id, rule_id), and the problems.

    An exception is a risk acceptance (D-105), so a row only counts when it
    could stand up in an audit: a rule it relaxes, a person in the HR file, a
    reason and a compensating control, the right approver, and an end date.
    A row that fails any check is reported and ignored, never half-applied:
    an invalid exception must not open a conflict.
    """
    review = _review_module()
    catalogue = review.catalogue()
    owners = review.owner_ids(catalogue, hr)  # owner title -> employee_ids holding that job
    by_id = {r["rule_id"]: r for r in rules}
    valid, problems, seen = {}, [], set()
    if not EXCEPTIONS_FILE.exists():
        return valid, problems
    with EXCEPTIONS_FILE.open(newline="", encoding="utf-8") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            where = f"sod-exceptions.csv:{n} {row.get('exception_id', '')}"
            bad = []
            rule = by_id.get(row["rule_id"].strip())
            eid = row["employee_id"].strip()
            if rule is None:
                bad.append(f"rule_id {row['rule_id']!r} is not a keycloak rule in sod-matrix.csv")
            if eid not in hr:
                bad.append(f"employee_id {eid!r} is not a valid row in the HR file")
            if row["exception_id"] in seen:
                bad.append("exception_id appears twice")
            seen.add(row["exception_id"])
            for column in ("reason", "compensating_control", "approval_ref"):
                if not row[column].strip():
                    bad.append(f"{column} is empty")

            # Who may approve: a role owner within the appetite (RACI row 4),
            # the board above it (row 5). Nobody approves their own exception.
            appetite, approver = row["appetite"].strip(), row["approved_by"].strip()
            if approver == eid:
                bad.append("nobody may approve their own exception")
            elif appetite == "above":
                if approver != "board":
                    bad.append("a risk above the appetite needs approved_by = board (RACI row 5)")
            elif appetite == "within":
                if rule is not None:
                    allowed = (owners.get(catalogue[rule["role_a"]]["owner"], set())
                               | owners.get(catalogue[rule["role_b"]]["owner"], set()))
                    if approver not in allowed:
                        bad.append(f"approved_by {approver!r} does not own {rule['role_a']} or {rule['role_b']}")
            else:
                bad.append("appetite must be within or above")

            # Every exception ends, and no later than one review cycle after it
            # was approved, so it cannot quietly become permanent.
            try:
                start = dt.date.fromisoformat(row["approved_on"].strip())
                end = dt.date.fromisoformat(row["expires_on"].strip())
            except ValueError:
                bad.append("approved_on and expires_on must be YYYY-MM-DD")
            else:
                if end < start:
                    bad.append("expires_on is before approved_on")
                elif (end - start).days > MAX_EXCEPTION_DAYS:
                    bad.append(f"lasts {(end - start).days} days; the limit is {MAX_EXCEPTION_DAYS}")
                elif start > today:
                    bad.append(f"not in force until {start}")
                elif end < today:
                    bad.append(f"expired on {end}")

            if bad:
                problems += [f"{where}: {b}" for b in bad]
                continue
            valid[(eid, rule["rule_id"])] = row
    return valid, problems


def conflicts(role_names, rules):
    """The rules a set of roles breaks: both roles of the pair are in the set."""
    return [r for r in rules if r["role_a"] in role_names and r["role_b"] in role_names]
