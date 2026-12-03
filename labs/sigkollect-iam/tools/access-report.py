#!/usr/bin/env python3
"""Inactive and orphaned account report. Reads only; changes nothing.

SigKollect is fictional. Lab 3, milestone 1. It signs in as the read-only
sigkollect-reports service account (D-98) and compares Keycloak's users and
sign-in events with the HR file.

    python3 tools/access-report.py
    python3 tools/access-report.py --today 2027-01-17     # as if 46 days later
    python3 tools/access-report.py --csv reports/access-2026-12-02.csv

Sections:
  dormant   enabled, no sign-in for more than 45 days (CIS v8.1 safeguard 5.3);
            an account with no sign-in on record counts from the day it was made
  orphan    no employee_id, or one the HR file does not list
  hr-row    the HR file lists the employee_id, but the row failed validation
  leaver    HR says the person has gone, but the account is still enabled
Standard library only. Run from lab3-iam/.
"""
import argparse
import csv
import datetime as dt
import sys

from jml import (BASE_URL, ENV_FILE, HR_FILE, Keycloak, check_base_url, desired_state,
                 load_hr, read_env)

CLIENT_ID = "sigkollect-reports"
DORMANT_DAYS = 45  # CIS Controls v8.1, safeguard 5.3 (IG1)


def day(ms):
    """Keycloak stores times as milliseconds since 1970, in UTC."""
    return dt.datetime.fromtimestamp(ms / 1000, dt.timezone.utc).date()


def last_logins(kc):
    """Latest LOGIN event per user id, read a page at a time.

    Keycloak keeps no last-login field on the user, so the events are the only
    record. If events expire (Realm settings > Events), an old sign-in can
    vanish and an active person look dormant: the report says so instead of
    guessing.
    """
    latest, first = {}, 0
    while True:
        page, _ = kc.call("GET", f"/events?type=LOGIN&first={first}&max=100")
        for event in page:
            uid, when = event.get("userId"), event["time"]
            if uid and when > latest.get(uid, 0):
                latest[uid] = when
        if len(page) < 100:
            return latest
        first += 100


def build(kc, hr, today, rejected=frozenset()):
    rows = []
    logins = last_logins(kc)
    for u in kc.users():
        if u["username"].startswith("service-account-"):
            continue
        eid = (u.get("attributes") or {}).get("employee_id", [None])[0]
        person = hr.get(eid)
        last = logins.get(u["id"])
        since = day(last) if last else day(u["createdTimestamp"])
        idle = (today - since).days
        base = {
            "username": u["username"],
            "employee_id": eid or "",
            "enabled": u["enabled"],
            # No LOGIN event is not proof of "never": events can expire. Say
            # what the record holds, not more.
            "last_sign_in": day(last).isoformat() if last else "none on record",
            "idle_days": idle,
            "manager_id": person["manager_id"] if person else "",
        }
        if not eid:
            rows.append({**base, "finding": "orphan", "detail": "no employee_id: made outside the HR process"})
            continue
        if person is None and eid in rejected:
            rows.append({**base, "finding": "hr-row", "detail": f"{eid}'s HR row is invalid: HR to fix"})
            continue
        if person is None:
            rows.append({**base, "finding": "orphan", "detail": f"{eid} is not in the HR file"})
            continue
        state, why = desired_state(person, today)
        if state == "leaver" and u["enabled"]:
            rows.append({**base, "finding": "leaver", "detail": f"still enabled: {why}"})
            continue
        if u["enabled"] and idle > DORMANT_DAYS:
            if last:
                detail = f"last sign-in {day(last)}, {idle} days idle (limit {DORMANT_DAYS})"
            else:
                detail = (f"no sign-in on record; account made {since}, {idle} days ago "
                          f"(limit {DORMANT_DAYS})")
            rows.append({**base, "finding": "dormant", "detail": detail})
    return rows, logins


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today())
    parser.add_argument("--csv", help="also write the findings to this CSV file")
    args = parser.parse_args()

    check_base_url(BASE_URL)
    secret = read_env(ENV_FILE).get("KC_REPORTS_CLIENT_SECRET", "")
    if not secret or secret in ("change-me", "paste-from-console"):
        sys.exit("Set KC_REPORTS_CLIENT_SECRET in .env (Clients > sigkollect-reports > Credentials)")
    kc = Keycloak(BASE_URL, secret, client_id=CLIENT_ID)

    # The report only needs to know who is employed; role names are not
    # checked here, so every catalogue role is accepted as known.
    hr, problems, rejected = load_hr(HR_FILE, known_roles=_AnyRole())
    rows, logins = build(kc, hr, args.today, rejected)

    print(f"Access report · as of {args.today} · dormant after {DORMANT_DAYS} days\n")
    realm, _ = kc.call("GET", "")
    expiry = realm.get("eventsExpiration")
    kept = f"kept {expiry // 86400} days" if expiry else "kept with no expiry set"
    print(f"  Sign-ins on record for {len(logins)} account(s); events are {kept}.")
    if expiry and expiry // 86400 < DORMANT_DAYS:
        print(f"  WARNING: events expire before {DORMANT_DAYS} days, so active people can look dormant.")
    print()
    for p in problems:
        print(f"  HR ROW SKIPPED  {p}")
    order = {"leaver": 0, "hr-row": 1, "orphan": 2, "dormant": 3}
    for r in sorted(rows, key=lambda r: (order[r["finding"]], r["username"])):
        state = "enabled" if r["enabled"] else "disabled"
        print(f"  {r['finding'].upper():<8} {r['username']:<38} {r['employee_id'] or '-':<8} "
              f"{state:<9} {r['detail']}")
    counts = {k: sum(r["finding"] == k for r in rows) for k in order}
    print(f"\n  {counts['leaver']} leaver(s) still enabled, {counts['hr-row']} invalid HR row(s), "
          f"{counts['orphan']} orphan(s), {counts['dormant']} dormant. "
          "Each needs a person's decision; nothing was changed.")

    if args.csv:
        with open(args.csv, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=["finding", "username", "employee_id", "enabled",
                                              "last_sign_in", "idle_days", "manager_id", "detail"])
            w.writeheader()
            w.writerows(rows)
        print(f"  Written to {args.csv}")


class _AnyRole(dict):
    def __contains__(self, key):
        return True


if __name__ == "__main__":
    main()
