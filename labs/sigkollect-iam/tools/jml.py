#!/usr/bin/env python3
"""Joiners, movers and leavers: make Keycloak match the HR file.

SigKollect is fictional. This is lab 3, way 3 (D-94): the HR export is the only
source of truth, and Keycloak is changed to match it, never the other way round.

    python3 tools/jml.py               # dry run: print the plan, change nothing
    python3 tools/jml.py --apply       # carry the plan out
    python3 tools/jml.py --today 2027-01-05   # plan as if it were another day

It signs in as the sigkollect-jml service account (D-96), whose secret is read
from .env. Standard library only. Run from lab3-iam/.
"""
import argparse
import csv
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HR_FILE = ROOT / "data" / "hr-export.csv"
ENV_FILE = ROOT / ".env"
BASE_URL = "http://localhost:8080"
REALM = "sigkollect"
CLIENT_ID = "sigkollect-jml"
BASE_ROLE = "ROLE-BASE"
COLUMNS = ["employee_id", "given_name", "family_name", "work_email", "team", "job_title",
           "roles", "manager_id", "employment_type", "start_date", "end_date", "status",
           "last_updated"]
EMPLOYEE_ID = re.compile(r"^SK-[0-9]{4}$")
ROLE_NAME = re.compile(r"^ROLE-[A-Z]+(-[A-Z]+)*$")
EMAIL = re.compile(r"^[a-z0-9.]+@sigkollect\.example$")
STATUSES = {"active", "suspended", "left"}
EMPLOYMENT_TYPES = {"employee", "contractor"}
# Separate admin accounts (D-107 to D-109): listed in admin-accounts.csv, only
# for holders of ROLE-IT-ADMIN, named adm.<daily local part>@<domain>.
ADMIN_FILE = ROOT / "admin-accounts.csv"
ADMIN_PREFIX = "adm."
ADMIN_QUALIFYING_ROLE = "ROLE-IT-ADMIN"
ADMIN_REQUIRED_ACTIONS = ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]
# HR columns copied onto each daily account as user attributes, for the
# attribute-based rule on customer data (D-116). The realm's user profile must
# declare each one, admin-only, or Keycloak drops it (checked before --apply).
SYNCED_ATTRIBUTES = ["employment_type"]


# --- Settings and secrets -----------------------------------------------------

def catalogue_roles():
    """Every role name in role-catalogue.md, plus ROLE-BASE. The one list all
    three tools validate the HR file against, so they agree on a bad row."""
    text = (ROOT / "role-catalogue.md").read_text(encoding="utf-8")
    return {BASE_ROLE} | set(re.findall(r"ROLE-[A-Z-]+[A-Z]", text))


def csv_safe(value):
    """Make account and HR text inert in a spreadsheet.

    A cell that starts with = + - @ (or a tab or carriage return) can run as a
    formula when an owner opens the sheet in Excel or Sheets (CSV injection).
    A leading apostrophe makes it plain text. Numbers are left alone.
    """
    if isinstance(value, str) and value[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + value
    return value


def read_env(path):
    """KEY=VALUE lines from .env. The secret stays in memory and is never printed."""
    env = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            env[key.strip()] = value.strip()
    return env


def check_base_url(url):
    """Refuse to send the client secret in clear text to anything but this laptop.

    The lab runs Keycloak over plain HTTP on 127.0.0.1 (D-95). Over HTTP to any
    other host, the secret and every token would cross the network readable.
    """
    parts = urllib.parse.urlsplit(url)
    if parts.scheme == "https":
        return
    if parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1"):
        return
    sys.exit(f"Refusing {url}: plain HTTP is only allowed to localhost")


# --- Keycloak Admin REST API client ------------------------------------------

class Keycloak:
    """A small client for the calls this script needs, so each one is visible."""

    def __init__(self, base_url, client_secret, client_id=CLIENT_ID):
        self.base = base_url
        self.secret = client_secret
        self.client_id = client_id
        self.token = None
        self.expires = 0.0

    def _token(self):
        # Client credentials grant: the script proves it is sigkollect-jml with
        # its secret. No user, no password. A token lasts minutes, so it is
        # fetched again shortly before it expires instead of being stored.
        if self.token and time.time() < self.expires - 30:
            return self.token
        body = urllib.parse.urlencode({
            "grant_type": "client_credentials",
            "client_id": self.client_id,
            "client_secret": self.secret,
        }).encode()
        req = urllib.request.Request(
            f"{self.base}/realms/{REALM}/protocol/openid-connect/token", data=body)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.load(resp)
        except urllib.error.HTTPError as err:
            # Print Keycloak's error code only. The request body holds the secret.
            reason = json.loads(err.read() or b"{}").get("error", err.code)
            sys.exit(f"Token request for {self.client_id} refused: {reason}. Check its secret in .env")
        self.token = data["access_token"]
        self.expires = time.time() + data["expires_in"]
        return self.token

    def call(self, method, path, body=None, ok=(200, 201, 204)):
        url = f"{self.base}/admin/realms/{REALM}{path}"
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(url, data=data, method=method, headers={
            "Authorization": f"Bearer {self._token()}",
            "Content-Type": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read()
                return json.loads(raw) if raw else None, resp.headers
        except urllib.error.HTTPError as err:
            if err.code in ok:
                return None, err.headers
            detail = err.read().decode(errors="replace")[:200]
            raise RuntimeError(f"{method} {path} -> {err.code} {detail}") from None

    def users(self):
        """Every user in the realm, a page at a time."""
        found, first = [], 0
        while True:
            page, _ = self.call("GET", f"/users?briefRepresentation=false&first={first}&max=100")
            found += page
            if len(page) < 100:
                return found
            first += 100

    def role(self, name):
        role, _ = self.call("GET", f"/roles/{urllib.parse.quote(name)}")
        return role

    def user_roles(self, user_id):
        """Realm roles mapped directly to the user: the ones a DELETE can remove."""
        roles, _ = self.call("GET", f"/users/{user_id}/role-mappings/realm")
        return roles

    def effective_roles(self, user_id):
        """Every realm role the user has, including roles inside a composite.

        Used for segregation of duties: a conflicting role reached through a
        composite is still held, even though it cannot be removed directly.
        """
        roles, _ = self.call("GET", f"/users/{user_id}/role-mappings/realm/composite")
        return roles


# --- The HR file --------------------------------------------------------------

def parse_date(value, field, problems, eid):
    if not value:
        return None
    try:
        return dt.date.fromisoformat(value)
    except ValueError:
        problems.append(f"{eid}: {field} {value!r} is not YYYY-MM-DD")
        return None


def load_hr(path, known_roles):
    """Validate every row before acting on any of it.

    A bad row is reported and skipped, never guessed at: a typo in a roles
    cell must not grant the wrong access. Returns the valid rows, the problems,
    and the employee_ids whose row was rejected, so the tools can say "fix the
    HR row" instead of mistaking that person's account for an orphan. An
    employee_id that appears twice is ambiguous, so none of its rows is used.
    """
    rows, problems, seen, rejected = {}, [], set(), set()
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != COLUMNS:
            sys.exit(f"{path.name}: columns differ from hr-columns.md: {reader.fieldnames}")
        for row in reader:
            eid = row["employee_id"].strip()
            bad = []
            if not EMPLOYEE_ID.match(eid):
                bad.append(f"employee_id {eid!r} is not SK-0000")
            if eid in seen:
                bad.append("employee_id appears twice")
            seen.add(eid)
            if not EMAIL.match(row["work_email"]):
                bad.append(f"work_email {row['work_email']!r} is not a company address")
            elif row["work_email"].startswith(ADMIN_PREFIX):
                # adm. is reserved for admin accounts (D-108); a daily account
                # with that prefix would be skipped by the daily plan.
                bad.append(f"work_email may not start with {ADMIN_PREFIX!r}: that prefix marks admin accounts")
            if row["status"] not in STATUSES:
                bad.append(f"status {row['status']!r}")
            roles = [r for r in row["roles"].split(";") if r]
            for r in roles:
                if not ROLE_NAME.match(r) or r not in known_roles:
                    bad.append(f"role {r!r} is not in the catalogue")
            if BASE_ROLE in roles:
                bad.append(f"{BASE_ROLE} is given to everyone and must not be listed")
            start = parse_date(row["start_date"], "start_date", bad, eid)
            end = parse_date(row["end_date"], "end_date", bad, eid)
            if row["employment_type"] not in EMPLOYMENT_TYPES:
                # Checked before the end_date rule: a typo such as "Contractor"
                # would otherwise skip the rule that a contractor must have an end.
                bad.append(f"employment_type {row['employment_type']!r} is not employee or contractor")
            elif row["employment_type"] == "contractor" and not end:
                bad.append("contractor without an end_date")
            if start is None and not any("start_date" in b for b in bad):
                bad.append("start_date is empty")
            if bad:
                problems += [f"{eid or '(no id)'}: {b}" for b in bad]
                if EMPLOYEE_ID.match(eid):
                    rejected.add(eid)
                continue
            rows[eid] = {**row, "roles": set(roles), "start": start, "end": end}
    for eid in rejected:
        rows.pop(eid, None)  # a duplicate: the first copy was accepted before the second was seen
    return rows, problems, rejected


def desired_state(row, today):
    """What the account should look like today, and why.

    When two columns disagree, the safer reading wins: an end_date in the past
    makes a leaver even if status still says active (D-93). Access ends at the
    end of the last day, so end_date itself is still a working day.
    """
    if row["status"] == "left":
        return "leaver", "status is left"
    if row["end"] and row["end"] < today:
        note = " (status still says active: HR to fix)" if row["status"] == "active" else ""
        return "leaver", f"end_date {row['end']} has passed{note}"
    if row["status"] == "suspended":
        return "suspended", "status is suspended"
    if row["start"] > today:
        return "future", f"starts {row['start']}"
    return "active", "employed"


# --- Planning -----------------------------------------------------------------

def plan(hr, users, kc, today, rejected=frozenset(), sod_rules=(), sod_exceptions=None):
    """Compare HR with Keycloak and list the changes, without making any.

    An account whose HR row was rejected is left alone and reported, not
    treated as an orphan: the person exists, their row needs fixing.
    """
    actions, report = [], []
    sod_exceptions = sod_exceptions or {}

    def held_back(eid, have, want):
        """Roles not to grant, so no grant completes a conflicting pair (D-104).

        Preventive segregation of duties: when the HR file asks for both roles
        of a pair in sod-matrix.csv, the role the person does not hold yet is
        withheld, unless an exception in force covers this person and rule.
        A pair already held is not removed here; sod-check.py reports it.
        """
        out = set()
        for rule in sod_rules:
            a, b = rule["role_a"], rule["role_b"]
            # A pair counts when the person would end up with both: asked for
            # in the HR file, or still held after removals (a composite role
            # cannot be removed directly).
            if a in (want | have) and b in (want | have) and (eid, rule["rule_id"]) not in sod_exceptions:
                missing = {a, b} - have
                if missing:
                    out |= missing
                    report.append(("SoD", eid, f"{rule['rule_id']}: not granting {', '.join(sorted(missing))}; "
                                               f"{a} with {b} needs an exception in force"))
        return out
    by_eid, by_name = {}, {}
    for u in users:
        if u.get("serviceAccountClientId"):
            continue  # Keycloak's own accounts for clients, not people (by marker, not by name)
        by_name[u["username"]] = u
        if u["username"].startswith(ADMIN_PREFIX):
            continue  # admin accounts share the employee_id; plan_admins() handles them
        eid = (u.get("attributes") or {}).get("employee_id", [None])[0]
        if eid:
            by_eid[eid] = u

    for eid, row in sorted(hr.items()):
        state, why = desired_state(row, today)
        if "HR to fix" in why:
            report.append(("HR data", eid, why))
        user = by_eid.get(eid)
        want_roles = row["roles"] | {BASE_ROLE}

        if user is None:
            if state != "active":
                continue  # a future joiner, a past leaver: nothing to create yet
            clash = by_name.get(row["work_email"])
            if clash:
                # An account with this username exists but is not linked to an
                # employee_id. Linking it by name alone would hand this person
                # whatever that account already holds. A person must decide.
                report.append(("Conflict", eid, f"username {row['work_email']} is taken by an unlinked account"))
                continue
            grant = want_roles - held_back(eid, set(), want_roles)
            actions.append(("create", eid, row, sorted(grant), "joiner"))
            continue

        if state in ("leaver", "suspended", "future"):
            if user["enabled"]:
                actions.append(("disable", eid, user, None, why))
            continue

        # Attributes before roles: someone who becomes a contractor must carry
        # that label before any new role is granted, so no moment exists where
        # they hold the role and still look like an employee (D-116).
        attrs = user.get("attributes") or {}
        stale = [f"{a}={row[a]}" for a in SYNCED_ATTRIBUTES if attrs.get(a, [None])[0] != row[a]]
        if stale:
            actions.append(("set attributes", eid, user, stale, "copied from the HR file"))

        have = {r["name"] for r in kc.user_roles(user["id"]) if ROLE_NAME.match(r["name"])}
        remove = sorted(have - want_roles)
        # Judge conflicts on what the person will still hold after the
        # removals, counting roles inside composites (effective roles).
        effective = {r["name"] for r in kc.effective_roles(user["id"])}
        remaining = (effective - set(remove)) | (have - set(remove))
        add = sorted(want_roles - have - held_back(eid, remaining, want_roles))
        if remove:
            # Removing is the point of a mover check: without it, people keep
            # every role they ever held (privilege creep, lab 2 R-10). Removals
            # go first, so a failed run never leaves the old and new role of a
            # conflicting pair held together.
            actions.append(("remove roles", eid, user, remove, "no longer in the HR file"))
        if add:
            actions.append(("add roles", eid, user, add, "mover or new role"))
        if not user["enabled"]:
            # Enable last. If a role change fails, the run stops with the
            # account still disabled, not enabled with its old roles.
            actions.append(("enable", eid, user, None, "back from suspension or rehired"))

    for u in users:
        if u.get("serviceAccountClientId") or u["username"].startswith(ADMIN_PREFIX):
            continue
        eid = (u.get("attributes") or {}).get("employee_id", [None])[0]
        if not eid:
            report.append(("Orphan", u["username"], "no employee_id: created outside the HR process"))
        elif eid in rejected:
            report.append(("HR row", u["username"], f"{eid}'s HR row is invalid: nothing changed until HR fixes it"))
        elif eid not in hr:
            report.append(("Orphan", u["username"], f"{eid} is not in the HR file"))
    return actions, report


def load_admins(hr):
    """Rows of admin-accounts.csv that may have an admin account, and the problems.

    A row counts only for a valid HR row that holds ROLE-IT-ADMIN in the HR file
    (D-108), with the agreed username. Anything else is reported, not guessed.
    """
    wanted, problems = {}, []
    if not ADMIN_FILE.exists():
        return wanted, problems
    with ADMIN_FILE.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        rows = [{k: (v or "").strip() for k, v in r.items() if k} for r in reader]
    if not {"employee_id", "admin_username"} <= set(reader.fieldnames or []):
        problems.append("admin-accounts.csv: needs the columns employee_id and admin_username; no row used")
        return wanted, problems
    for n, row in enumerate(rows, start=2):
        eid, name = row["employee_id"], row["admin_username"]
        person = hr.get(eid)
        where = f"admin-accounts.csv:{n} {eid}"
        if person is None:
            problems.append(f"{where}: not a valid row in the HR file")
        elif ADMIN_QUALIFYING_ROLE not in person["roles"]:
            problems.append(f"{where}: does not hold {ADMIN_QUALIFYING_ROLE} in the HR file")
        elif name != ADMIN_PREFIX + person["work_email"]:
            problems.append(f"{where}: admin_username must be {ADMIN_PREFIX + person['work_email']}")
        elif eid in wanted:
            problems.append(f"{where}: listed twice")
        else:
            wanted[eid] = {**row, "person": person}
    return wanted, problems


def plan_admins(hr, wanted, users, kc, today):
    """Admin accounts follow the person: created while they are active and
    listed, disabled the moment either stops being true.

    An admin account is a second identity for the same employee_id. It holds
    no daily role and no admin role: elevation grants rights for a few hours
    (D-107). Its owner must set a password and enrol an authenticator app at
    first sign-in (D-109), so no privileged account exists without MFA.
    """
    actions, report = [], []
    admins = {u["username"]: u for u in users if u["username"].startswith(ADMIN_PREFIX)}
    should_exist = set()
    for eid, row in sorted(wanted.items()):
        state, _ = desired_state(row["person"], today)
        if state == "active":
            should_exist.add(row["admin_username"].strip())
    for eid, row in sorted(wanted.items()):
        name = row["admin_username"].strip()
        user = admins.get(name)
        if name in should_exist and user is None:
            actions.append(("create admin", eid, row, None, "listed in admin-accounts.csv"))
        elif user is not None:
            linked = (user.get("attributes") or {}).get("employee_id", [None])[0]
            if linked != eid:
                report.append(("Conflict", name, f"exists but is linked to {linked}, not {eid}: a person must decide"))
    expected = {r["admin_username"].strip(): e for e, r in wanted.items()}
    for name, user in sorted(admins.items()):
        eid = (user.get("attributes") or {}).get("employee_id", [None])[0]
        if name in should_exist and eid != expected.get(name):
            # The right name but the wrong person: never kept enabled, never
            # relinked. A person resolves it (D-123).
            if user["enabled"]:
                actions.append(("disable", eid or name, user, None,
                                f"admin account linked to {eid}, not {expected.get(name)}: disabled for review"))
            continue
        if name not in should_exist:
            if user["enabled"]:
                why = "the person is not active, or no longer listed in admin-accounts.csv"
                actions.append(("disable", eid or name, user, None, f"admin account: {why}"))
            continue
        if not user["enabled"]:
            wanted_eid = next((e for e, r in wanted.items() if r["admin_username"].strip() == name), None)
            if eid != wanted_eid:
                report.append(("Conflict", name, f"disabled and linked to {eid}, not {wanted_eid}: not enabled"))
                continue
            actions.append(("enable", eid, user, None, "admin account: listed and the person is active"))
        daily = sorted(r["name"] for r in kc.user_roles(user["id"]) if ROLE_NAME.match(r["name"]))
        if daily:
            report.append(("Admin", name, f"holds daily roles {', '.join(daily)}: an admin account should hold none"))
    return actions, report


def apply(actions, kc, role_ids):
    """Carry the plan out. Disables go first, so a failed create or grant can
    never stop a revocation. A failed step is reported and the run goes on;
    later steps for the same person are skipped, since they depend on it
    (attributes before roles, removals before additions). Returns the number
    of failed or skipped steps (D-123)."""
    ordered = [a for a in actions if a[0] == "disable"] + [a for a in actions if a[0] != "disable"]
    failed, broken = 0, set()
    for kind, eid, target, roles, _ in ordered:
        if eid in broken and kind != "disable":
            # A disable always runs: a failed daily disable must not stop the
            # same person's admin account being disabled (D-124).
            failed += 1
            print(f"  SKIPPED   {kind} {eid}: an earlier step for this person failed")
            continue
        try:
            _apply_one(kind, eid, target, roles, kc, role_ids)
        except (RuntimeError, OSError) as err:
            # OSError covers timeouts and lost connections: the outcome of that
            # step is unknown, so the person's later steps wait (D-124).
            failed += 1
            broken.add(eid)
            print(f"  FAILED    {kind} {eid}: {err}")
    return failed


def _apply_one(kind, eid, target, roles, kc, role_ids):
    if kind == "create":
        row = target
        _, headers = kc.call("POST", "/users", {
            "username": row["work_email"],
            "email": row["work_email"],
            "firstName": row["given_name"],
            "lastName": row["family_name"],
            "enabled": True,
            "attributes": {"employee_id": [eid], **{a: [row[a]] for a in SYNCED_ATTRIBUTES}},
        })
        user_id = headers["Location"].rsplit("/", 1)[1]
        kc.call("POST", f"/users/{user_id}/role-mappings/realm", [role_ids[r] for r in roles])
    elif kind == "create admin":
        person, name = target["person"], target["admin_username"].strip()
        # No role at all, and no password: the owner sets one at first
        # sign-in, from a one-time password an admin hands over (D-109).
        kc.call("POST", "/users", {
            "username": name,
            "email": name,
            "firstName": person["given_name"],
            # The same name as the daily account: Keycloak's person-name check
            # refuses characters such as brackets, and the adm. username
            # already marks it as the admin account.
            "lastName": person["family_name"],
            "enabled": True,
            "attributes": {"employee_id": [eid]},
            "requiredActions": ADMIN_REQUIRED_ACTIONS,
        })
    elif kind in ("disable", "enable"):
        # Disable, never delete: the account and its admin events stay for
        # the audit trail. Deletion comes later, after log retention.
        # Read the account again first: the plan's copy is from before this
        # run, and sending it back would undo an attribute set earlier in it.
        user, _ = kc.call("GET", f"/users/{target['id']}")
        kc.call("PUT", f"/users/{target['id']}", dict(user, enabled=(kind == "enable")))
    elif kind == "set attributes":
        # Send the whole account back with the changed values merged in:
        # a PUT with only the new attribute would drop employee_id.
        user, _ = kc.call("GET", f"/users/{target['id']}")
        attrs = dict(user.get("attributes") or {})
        attrs.update({k: [v] for k, v in (item.split("=", 1) for item in roles)})
        kc.call("PUT", f"/users/{target['id']}", dict(user, attributes=attrs))
    elif kind == "add roles":
        kc.call("POST", f"/users/{target['id']}/role-mappings/realm", [role_ids[r] for r in roles])
    elif kind == "remove roles":
        # Take the role from what the user holds, not from the catalogue: a
        # role retired from the catalogue must still be removable.
        held = {r["name"]: {"id": r["id"], "name": r["name"]} for r in kc.user_roles(target["id"])}
        kc.call("DELETE", f"/users/{target['id']}/role-mappings/realm",
                [held[r] for r in roles if r in held])


# --- Main ---------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--apply", action="store_true", help="make the changes (default: dry run)")
    parser.add_argument("--today", type=dt.date.fromisoformat, default=dt.date.today(),
                        help="plan as of this date, YYYY-MM-DD")
    args = parser.parse_args()

    check_base_url(BASE_URL)
    secret = read_env(ENV_FILE).get("KC_JML_CLIENT_SECRET", "")
    if not secret or secret in ("change-me", "paste-from-console"):
        sys.exit("Set KC_JML_CLIENT_SECRET in .env (Clients > sigkollect-jml > Credentials)")
    kc = Keycloak(BASE_URL, secret)

    known = {}
    for name in sorted(catalogue_roles()):
        try:
            role = kc.role(name)
            known[name] = {"id": role["id"], "name": role["name"]}
        except RuntimeError:
            pass
    if BASE_ROLE not in known:
        sys.exit("Cannot read realm roles. The service account needs realm-management view-realm")

    hr, problems, rejected = load_hr(HR_FILE, known)
    import sod  # imported here: sod.py itself imports this module
    sod_rules = sod.load_rules()
    sod_exceptions, sod_problems = sod.load_exceptions(sod_rules, hr, args.today)
    users = kc.users()
    actions, report = plan(hr, users, kc, args.today, rejected, sod_rules, sod_exceptions)
    admins_wanted, admin_problems = load_admins(hr)
    admin_actions, admin_report = plan_admins(hr, admins_wanted, users, kc, args.today)
    actions += admin_actions
    report += admin_report
    problems += admin_problems

    mode = "APPLY" if args.apply else "DRY RUN (nothing changed; add --apply)"
    print(f"JML {mode} · as of {args.today} · {len(hr)} valid HR rows\n")
    for p in problems:
        print(f"  SKIPPED  {p}")
    for p in sod_problems:
        print(f"  SOD EXCEPTION IGNORED  {p}")
    if problems or sod_problems:
        print()
    for kind, eid, _, roles, why in actions:
        extra = f" {', '.join(roles)}" if roles else ""
        print(f"  {kind.upper():<13} {eid}{extra}  ({why})")
    if not actions:
        print("  No changes: Keycloak matches the HR file.")
    print()
    for kind, who, why in report:
        print(f"  {kind.upper():<9} {who}: {why}")

    writes_attributes = any(kind in ("create", "set attributes") for kind, *_ in actions)
    withheld = 0
    if args.apply and actions and writes_attributes:
        # Keycloak silently drops an attribute its user profile does not
        # declare. Hold back only the actions that write it (D-120): a leaver
        # must still be disabled while the declaration is missing.
        try:
            declared = {a["name"] for a in kc.call("GET", "/users/profile")[0]["attributes"]}
        except (RuntimeError, OSError) as err:
            print(f"\n  Could not read the user profile ({err}): treating it as undeclared.")
            declared = set()
        missing = [a for a in SYNCED_ATTRIBUTES if a not in declared]
        if missing:
            # A grant or enable for someone whose attribute cannot be written
            # waits too: a new contractor must not get a role while still
            # labelled employee (D-116, D-123). Removals and disables still run.
            waiting = {a[1] for a in actions if a[0] == "set attributes"}
            hold = lambda a: a[0] in ("create", "set attributes") or (a[0] in ("add roles", "enable") and a[1] in waiting)
            held = [a for a in actions if hold(a)]
            withheld = len(held)
            actions = [a for a in actions if not hold(a)]
            print(f"\n  HELD BACK {len(held)} create, attribute and dependent action(s): declare {', '.join(missing)} "
                  "in Realm settings > User profile (admin view and edit only), then run again.")
    if args.apply and actions:
        failed = apply(actions, kc, known)
        print(f"\nApplied {len(actions) - failed} of {len(actions)} changes. Each is in Events > Admin events, "
              "made by service-account-sigkollect-jml.")
        if failed:
            sys.exit(f"{failed} change(s) failed; fix the cause and run again")
    if withheld:
        sys.exit(f"{withheld} change(s) held back; declare the attribute and run again")


if __name__ == "__main__":
    main()
