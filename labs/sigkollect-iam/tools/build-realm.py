#!/usr/bin/env python3
"""Build the Keycloak realm import file from the role catalogue.

The role catalogue (role-catalogue.md) is the source of truth for roles. This
script reads its Roles table and writes realm/sigkollect-realm.json, which
Keycloak imports on its first start (D-94, way 1). Run it after every change to
the catalogue; never edit the JSON by hand.

Standard library only. Run from lab3-iam/: python3 tools/build-realm.py
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "role-catalogue.md"
OUT = ROOT / "realm" / "sigkollect-realm.json"
ROLE_ID = re.compile(r"^ROLE-[A-Z]+(-[A-Z]+)*$")


def load_roles():
    """Return the rows of the '## Roles' table as dicts, keyed by its header."""
    text = CATALOGUE.read_text(encoding="utf-8")
    section = text.split("## Roles", 1)[1].split("\n## ", 1)[0]
    rows = [line for line in section.splitlines() if line.startswith("|")]
    header = [c.strip() for c in rows[0].strip("|").split("|")]
    roles = []
    for line in rows[2:]:  # skip the header and the |---| line
        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) != len(header):
            sys.exit(f"role-catalogue.md: row has {len(cells)} cells, expected {len(header)}: {line}")
        row = dict(zip(header, cells))
        if not ROLE_ID.match(row["role_id"]):
            sys.exit(f"role-catalogue.md: bad role_id {row['role_id']!r}")
        if row["privileged"] not in ("yes", "no"):
            sys.exit(f"role-catalogue.md: {row['role_id']} privileged must be yes or no")
        # Keycloak replaces ${NAME} in an imported realm file with the value of
        # environment variable NAME, with no restriction on which one. A
        # catalogue cell holding ${KC_DB_PASSWORD} would put the database
        # password into a role description that any realm admin can read.
        for column, value in row.items():
            if "${" in value:
                sys.exit(f"role-catalogue.md: {row['role_id']} {column} contains '${{', which Keycloak would expand")
        roles.append(row)
    ids = [r["role_id"] for r in roles]
    if len(set(ids)) != len(ids):
        sys.exit("role-catalogue.md: duplicate role_id")
    return roles


def realm(roles):
    return {
        "realm": "sigkollect",
        "displayName": "SigKollect (fictional, lab 3)",
        "enabled": True,
        # Login hardening. Brute-force detection locks an account for a while
        # after repeated failures instead of for ever, so an attacker who knows
        # a username cannot lock its owner out on demand.
        "bruteForceProtected": True,
        "permanentLockout": False,
        "failureFactor": 5,
        "passwordPolicy": "length(12) and notUsername and notEmail",
        # Audit trail: sign-in events and every admin change, with the
        # changed representation, so a role grant can be traced to who made it.
        "eventsEnabled": True,
        "adminEventsEnabled": True,
        "adminEventsDetailsEnabled": True,
        "roles": {
            "realm": [
                {
                    "name": r["role_id"],
                    "description": f"{r['name']}: {r['job_function']}",
                    "attributes": {
                        "team": [r["team"]],
                        "owner": [r["owner"]],
                        "privileged": [r["privileged"]],
                    },
                }
                for r in roles
            ]
        },
    }


def main():
    roles = load_roles()
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(realm(roles), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    privileged = sum(r["privileged"] == "yes" for r in roles)
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(roles)} roles, {privileged} privileged")


if __name__ == "__main__":
    main()
