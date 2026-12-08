#!/usr/bin/env python3
"""Just-in-time elevation for admin accounts (D-107 to D-111).

SigKollect is fictional. Lab 3, milestone 2. An adm. account holds no admin role
by default. The CTO approves a window of at most 4 hours in elevations.csv; inside
that window the admin's adm. account gets one profile of realm-management roles,
and when the window ends the role is taken away.

    python3 tools/elevate.py status              # approvals and who holds admin roles now
    python3 tools/elevate.py grant EL-1          # grant an approval in force (secret typed)
    python3 tools/elevate.py expire              # remove whatever has no approval in force
    python3 tools/elevate.py expire --secret-from keychain   # the 15-minute launchd job

It signs in as the sigkollect-elevate client, which holds realm-admin: the only
account here that can change admin roles (the D-110 test). Its secret is typed
from Bitwarden. Only `expire` may read it from the macOS Keychain. That rule is
in this script, not in Keycloak: the Keychain item is readable by anything that
runs /usr/bin/security as this macOS user, and the secret itself holds
realm-admin (D-120). Standard library only. Run from lab3-iam/.
"""
import argparse
import csv
import datetime as dt
import getpass
import subprocess
import sys

import sod
from jml import (BASE_URL, HR_FILE, ROOT, Keycloak, catalogue_roles, check_base_url, desired_state,
                 load_admins, load_hr)

CLIENT_ID = "sigkollect-elevate"
APPROVALS_FILE = ROOT / "elevations.csv"
MAX_HOURS = 4                      # D-108
APPROVER_OWNS = "ROLE-IT-ADMIN"    # the owner of this role approves (the CTO, D-108)
PROFILES = {                       # D-108: least privilege per task
    "users": ["manage-users", "view-users", "view-events"],
    "realm": ["realm-admin"],
}
KEYCHAIN_SERVICE, KEYCHAIN_ACCOUNT = "sigkollect-elevate", "expire"


def get_secret(source):
    if source == "keychain":
        # `security` prints only the password, to this process; nothing is logged.
        out = subprocess.run(["/usr/bin/security", "find-generic-password", "-s", KEYCHAIN_SERVICE,
                              "-a", KEYCHAIN_ACCOUNT, "-w"], capture_output=True, text=True)
        if out.returncode != 0:
            sys.exit("No Keychain item sigkollect-elevate/expire (see README, elevation)")
        return out.stdout.strip()
    return getpass.getpass("sigkollect-elevate client secret (from Bitwarden): ")


def parse_time(value):
    """ISO 8601 with an offset, e.g. 2026-12-05T10:00+01:00. No offset, no guess."""
    t = dt.datetime.fromisoformat(value.strip())
    if t.tzinfo is None:
        raise ValueError("needs a UTC offset, e.g. +01:00")
    return t


def load_approvals(hr, admins, now):
    """Approvals in force now, keyed by request_id, plus all valid ones and the problems.

    An approval counts only if every check passes: an admin account that should
    exist, a known profile, a reason and a reference, the CTO as approver (never
    the person), and a window of at most 4 hours. A bad row is reported and never
    grants anything.
    """
    owners = sod._review_module()
    catalogue = owners.catalogue()
    # Only someone employed today can approve: a leaver's ID is not an approver.
    active = {e: r for e, r in hr.items() if desired_state(r, dt.date.today())[0] == "active"}
    approver_ids = owners.owner_ids(catalogue, active).get(catalogue[APPROVER_OWNS]["owner"], set())
    in_force, valid, problems = {}, {}, []
    if not APPROVALS_FILE.exists():
        return in_force, valid, problems
    with APPROVALS_FILE.open(newline="", encoding="utf-8") as f:
        # A short row leaves cells as None; treat a missing cell as empty so the
        # row is reported, not a crash that stops the expiry job.
        reader = csv.DictReader(f)
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in reader]
    needed = ["request_id", "employee_id", "profile", "reason", "approved_by", "approval_ref", "starts", "ends"]
    absent = [c for c in needed if c not in (reader.fieldnames or [])]
    if absent:
        problems.append(f"elevations.csv: missing column(s) {', '.join(absent)}; no approval counts")
        return in_force, valid, problems
    names = [c for c in reader.fieldnames if c]
    if len(names) != len(set(names)):
        # csv keeps only the last of two same-named columns: an ambiguous file
        # grants nothing (D-124).
        problems.append("elevations.csv: a column name appears twice; no approval counts")
        return in_force, valid, problems
    # A request_id written twice is ambiguous: nobody can tell which window the
    # CTO approved. Every copy is invalid, as jml.py does for a repeated
    # employee_id (D-117), so the job removes the access until the file is fixed.
    counts = {}
    for row in rows:
        rid = row["request_id"].strip()
        counts[rid] = counts.get(rid, 0) + 1
    for n, row in enumerate(rows, start=2):
        rid, eid = row["request_id"].strip(), row["employee_id"].strip()
        where, bad = f"elevations.csv:{n} {rid}", []
        if not rid:
            bad.append("request_id is empty")
        if counts[rid] > 1:
            bad.append(f"request_id appears {counts[rid]} times: no copy counts")
        if eid not in admins:
            bad.append(f"{eid} has no admin account that should exist (admin-accounts.csv, active)")
        if row["profile"].strip() not in PROFILES:
            bad.append(f"profile must be one of {', '.join(PROFILES)}")
        for column in ("reason", "approval_ref"):
            if not row[column].strip():
                bad.append(f"{column} is empty")
        approver = row["approved_by"].strip()
        if approver == eid:
            bad.append("nobody may approve their own elevation")
        elif approver not in approver_ids:
            bad.append(f"approved_by must be the owner of {APPROVER_OWNS} ({', '.join(sorted(approver_ids))})")
        try:
            start, end = parse_time(row["starts"]), parse_time(row["ends"])
        except ValueError as err:
            bad.append(f"starts and ends: {err}")
        else:
            if end <= start:
                bad.append("ends is not after starts")
            elif end - start > dt.timedelta(hours=MAX_HOURS):
                bad.append(f"window is {(end - start)}; the limit is {MAX_HOURS} hours")
        if bad:
            problems += [f"{where}: {b}" for b in bad]
            continue
        row = {**row, "start": start, "end": end, "admin_username": admins[eid], "employee_id": eid}
        valid[rid] = row
        if start <= now < end:
            in_force[rid] = row
    return in_force, valid, problems


class Realm:
    """The realm-management client and its roles, looked up once."""

    def __init__(self, kc):
        self.kc = kc
        found, _ = kc.call("GET", "/clients?clientId=realm-management")
        self.cid = found[0]["id"]
        self._roles = {}
        self._children = {}

    def role(self, name):
        if name not in self._roles:
            r, _ = self.kc.call("GET", f"/clients/{self.cid}/roles/{name}")
            self._roles[name] = {"id": r["id"], "name": r["name"]}
        return self._roles[name]

    def held(self, user_id):
        """Admin roles mapped directly to a user (not via a composite or a group)."""
        roles, _ = self.kc.call("GET", f"/users/{user_id}/role-mappings/clients/{self.cid}")
        return {r["name"]: {"id": r["id"], "name": r["name"]} for r in roles}

    def children(self, name):
        """Roles inside a composite admin role (realm-admin holds all the others)."""
        if name not in self._children:
            roles, _ = self.kc.call("GET", f"/clients/{self.cid}/roles/{name}/composites")
            self._children[name] = {r["name"] for r in roles or []}
        return self._children[name]

    def effective(self, user_id):
        """Every admin role the user has, including through a group or a composite."""
        roles, _ = self.kc.call("GET", f"/users/{user_id}/role-mappings/clients/{self.cid}/composite")
        return {r["name"] for r in roles}

    def grant(self, user_id, names):
        self.kc.call("POST", f"/users/{user_id}/role-mappings/clients/{self.cid}", [self.role(n) for n in names])

    def remove(self, user_id, held, names):
        self.kc.call("DELETE", f"/users/{user_id}/role-mappings/clients/{self.cid}", [held[n] for n in names])


def context(args, now):
    check_base_url(BASE_URL)
    hr, _, _ = load_hr(HR_FILE, known_roles=catalogue_roles())
    wanted, _ = load_admins(hr)
    # HR dates are calendar days in local time, as in jml.py; approval windows
    # stay offset-aware and are compared as instants.
    admins = {eid: r["admin_username"].strip() for eid, r in wanted.items()
              if desired_state(r["person"], dt.date.today())[0] == "active"}
    in_force, valid, problems = load_approvals(hr, admins, now)
    kc = Keycloak(BASE_URL, get_secret(args.secret_from), client_id=CLIENT_ID)

    def approvals_now():
        """Approvals in force at this moment, with the HR file, the admin roster
        and the approvals all read again (D-120, D-124): someone who left, or an
        approver who changed, while the secret prompt waited does not pass."""
        hr_now, _, _ = load_hr(HR_FILE, known_roles=catalogue_roles())
        wanted_now, _ = load_admins(hr_now)
        admins_now = {eid: r["admin_username"].strip() for eid, r in wanted_now.items()
                      if desired_state(r["person"], dt.date.today())[0] == "active"}
        return load_approvals(hr_now, admins_now, dt.datetime.now(dt.timezone.utc))[0]
    return kc, Realm(kc), in_force, valid, problems, approvals_now


def expire(kc, realm, approvals_now, quiet=False):
    """Take away every admin role that no approval in force allows (D-111).

    On adm. accounts the roles are removed, including any given by hand in the
    console. On anyone else's account they are reported: the script did not
    grant them. Service accounts are left alone. An approval counts only for
    the account it names, by username and by employee_id (D-120). Approvals are
    read again just before each removal, so a grant made while this run was
    scanning is not undone. A removal that fails is reported, the scan goes on,
    and the run ends with exit code 1.
    """
    def allowed_for(user):
        eid = (user.get("attributes") or {}).get("employee_id", [None])[0]
        names = set()
        for row in approvals_now().values():
            if row["admin_username"] == user["username"] and row["employee_id"] == eid:
                names.update(PROFILES[row["profile"]])
        return names

    removed, reported, failed = 0, 0, 0
    for u in kc.users():
        name = u["username"]
        if u.get("serviceAccountClientId"):
            continue  # a client's own account, found by marker, not by name (D-123)
        try:
            held = realm.held(u["id"])
            # Admin power that comes through a group or a composite role cannot
            # be removed here without knowing its source: report it for a
            # person. Roles inside a directly held composite (realm-admin) are
            # part of that mapping, not inherited from elsewhere (D-124).
            expected = set(held).union(*(realm.children(h) for h in held))
            inherited = sorted(realm.effective(u["id"]) - expected - allowed_for(u))
        except (RuntimeError, OSError) as err:
            failed += 1
            print(f"  FAILED    {name}: could not read admin roles ({err}); run expire again")
            continue
        if inherited:
            reported += 1
            print(f"  INHERITED {name}: {', '.join(inherited)} (through a group or composite: a person must decide)")
        if not held:
            continue
        extra = sorted(set(held) - allowed_for(u))
        if not extra:
            continue
        if name.startswith("adm."):
            try:
                realm.remove(u["id"], held, extra)
            except (RuntimeError, OSError) as err:
                failed += 1
                print(f"  FAILED    {name}: could not remove {', '.join(extra)} ({err}); run expire again")
                continue
            removed += 1
            print(f"  REMOVED   {name}: {', '.join(extra)} (no approval in force)")
        else:
            reported += 1
            print(f"  STRAY     {name}: {', '.join(extra)} (not an adm. account: a person must decide)")
    stamp = f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC " if quiet else ""
    tail = f", {failed} step(s) FAILED" if failed else ""
    print(f"  {stamp}Expiry: {removed} admin account(s) cleared, {reported} other account(s) reported{tail}.")
    return removed, reported, failed


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("step", choices=["status", "grant", "expire"])
    parser.add_argument("request_id", nargs="?")
    parser.add_argument("--secret-from", choices=["prompt", "keychain"], default="prompt")
    args = parser.parse_args()
    if args.secret_from == "keychain" and args.step != "expire":
        # The Keychain copy exists so a job can take power away unattended.
        # This script grants only with a typed secret. The stored secret could
        # still grant if read some other way: a convention, not a boundary (D-120).
        sys.exit("--secret-from keychain is allowed for expire only")
    now = dt.datetime.now(dt.timezone.utc)
    kc, realm, in_force, valid, problems, approvals_now = context(args, now)
    for p in problems:
        print(f"  APPROVAL IGNORED  {p}")

    if args.step == "expire":
        _, _, failed = expire(kc, realm, approvals_now, quiet=args.secret_from == "keychain")
        sys.exit(1 if failed else 0)

    # Every manual run clears expired elevations first. A failed removal makes
    # the whole run end with exit code 1, whatever else it did (D-123).
    _, _, expiry_failed = expire(kc, realm, approvals_now)

    if args.step == "status":
        print(f"\nApprovals in force at {now:%Y-%m-%d %H:%M} UTC: {len(in_force)}")
        for rid, r in sorted(in_force.items()):
            print(f"  {rid}  {r['admin_username']}  {r['profile']}  until {r['end']:%Y-%m-%d %H:%M %z}")
        # What Keycloak holds, shown apart from what the file approves (D-120).
        holders = [(u["username"], sorted(realm.held(u["id"]))) for u in kc.users()
                   if not u.get("serviceAccountClientId")]
        holders = [(n, roles) for n, roles in holders if roles]
        print(f"\nAccounts holding admin roles now: {len(holders)}")
        for n, roles in holders:
            print(f"  {n}  {', '.join(roles)}")
        sys.exit(1 if expiry_failed else 0)

    row = in_force.get(args.request_id or "")
    if row is None:
        why = "not valid (see above)" if args.request_id not in valid else "outside its window"
        sys.exit(f"{args.request_id}: {why}; nothing granted")
    user = [u for u in kc.users() if u["username"] == row["admin_username"]]
    if not user or not user[0]["enabled"]:
        sys.exit(f"{row['admin_username']} does not exist or is disabled; nothing granted")
    linked = (user[0].get("attributes") or {}).get("employee_id", [None])[0]
    if linked != row["employee_id"]:
        sys.exit(f"{row['admin_username']} is linked to {linked}, not {row['employee_id']}; nothing granted")
    names = PROFILES[row["profile"]]
    missing = [n for n in names if n not in realm.held(user[0]["id"])]
    # The secret prompt can take a while: check the window again at the moment
    # of the write, not only when the file was read (D-120).
    # Read the row again and compare it with the one checked above, in case the
    # file was edited while the prompt waited: same person, profile and window.
    fresh = approvals_now().get(args.request_id)
    if fresh is None:
        sys.exit(f"{args.request_id}: its window ended before the grant; nothing granted")
    if any(fresh[k] != row[k] for k in ("employee_id", "admin_username", "profile", "start", "end")):
        sys.exit(f"{args.request_id} changed in elevations.csv while waiting; nothing granted, run grant again")
    if missing:
        realm.grant(user[0]["id"], missing)
    print(f"\n  GRANTED   {row['admin_username']}: {', '.join(names)} under {args.request_id}, "
          f"until {row['end']:%Y-%m-%d %H:%M %z}. Logged as service-account-{CLIENT_ID}.")
    sys.exit(1 if expiry_failed else 0)


if __name__ == "__main__":
    main()
