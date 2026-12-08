#!/usr/bin/env python3
"""Segregation of duties check: who holds both roles of a conflicting pair. Reads only.

SigKollect is fictional. Lab 3, milestone 2 (D-104). jml.py stops new conflicts
at the moment of granting; this finds the ones that got past it: a role given
by hand in the console, a pair held before the rule existed, or an exception
that has expired. It signs in as the read-only sigkollect-reports client.

    python3 tools/sod-check.py
    python3 tools/sod-check.py --today 2027-03-10   # as if on another day

Exit code 1 when a conflict has no exception in force, so it can gate a run.
Standard library only. Run from lab3-iam/.
"""
import argparse
import datetime as dt
import sys

import sod
from jml import (BASE_URL, ENV_FILE, HR_FILE, Keycloak, catalogue_roles, check_base_url, load_hr,
                 read_env)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    args = parser.parse_args()

    check_base_url(BASE_URL)
    secret = read_env(ENV_FILE).get("KC_REPORTS_CLIENT_SECRET", "")
    if not secret or secret in ("change-me", "paste-from-console"):
        sys.exit("Set KC_REPORTS_CLIENT_SECRET in .env (Clients > sigkollect-reports > Credentials)")
    kc = Keycloak(BASE_URL, secret, client_id="sigkollect-reports")

    hr, _, _ = load_hr(HR_FILE, known_roles=catalogue_roles())
    rules = sod.load_rules()
    exceptions, problems = sod.load_exceptions(rules, hr, args.today)

    print(f"SoD check · as of {args.today} · {len(rules)} rule(s), {len(exceptions)} exception(s) in force\n")
    for p in problems:
        print(f"  EXCEPTION IGNORED  {p}")
    if problems:
        print()

    open_conflicts, covered, disabled = 0, 0, 0
    for u in kc.users():
        if u["username"].startswith("service-account-"):
            continue
        # Effective roles: a conflicting role reached through a composite is
        # still held (D-120). Removal stays a direct-mapping job in jml.py.
        held = {r["name"] for r in kc.effective_roles(u["id"])}
        broken = sod.conflicts(held, rules)
        if not broken:
            continue
        eid = (u.get("attributes") or {}).get("employee_id", [""])[0] or "(none)"
        for rule in broken:
            pair = f"{rule['role_a']} + {rule['role_b']}"
            if not u["enabled"]:
                # A disabled account cannot use either role; counted, not raised.
                disabled += 1
                continue
            ex = exceptions.get((eid, rule["rule_id"]))
            if ex:
                covered += 1
                print(f"  EXCEPTION  {rule['rule_id']}  {u['username']:<36} {eid:<8} {pair}: "
                      f"{ex['exception_id']} until {ex['expires_on']}")
            else:
                open_conflicts += 1
                print(f"  CONFLICT   {rule['rule_id']}  {u['username']:<36} {eid:<8} {pair} "
                      f"(risk {rule['risk_id'] or '-'})")

    print(f"\n  {open_conflicts} conflict(s) with no exception, {covered} covered by an exception, "
          f"{disabled} on disabled accounts. Nothing was changed.")
    sys.exit(1 if open_conflicts else 0)


if __name__ == "__main__":
    main()
