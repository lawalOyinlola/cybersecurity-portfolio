# Joiners, movers and leavers for a fictional payments company: SigKollect

The third lab in the SigKollect programme, milestone 1, puts the fictional company's identities in
Keycloak and lets one HR file decide every account: 15 roles from job functions, 43 fictional staff,
a joiners, movers and leavers script that runs on a least-privilege service account, a dormant and
orphaned account report, and a quarterly access review whose removals go through the HR file. A
role removed in the console comes back on the next run; a role removed in the HR file is gone, and
the admin log names who did each.

## ⏱️ Two-minute view

- **The situation.** SigKollect's IT lead creates accounts on request in Slack, with no reviews, and
  IT is not always told about leavers. [Lab 2](../sigkollect-risk/analysis.md) scored that as three
  risks: leavers keep their access (R-09), access wider than the work needs (R-10), and staff who
  misuse customer data through broad access (R-11).
- **What I built.** Keycloak 26.8.2 and PostgreSQL 18 in Docker Compose, in production mode and on
  the loopback address only; a role catalogue and an HR file; three Python scripts on the Admin REST
  API (lifecycle, report, review); and the 2026-Q4 access review.
- **The key findings.**
  - Keycloak 26.8.2, a patch release, refused every Admin API call from the custom service account
    with a 401 until the account's tokens carried the `kc-admin-api` scope.
  - The review removed a payout approver role from a support team lead, so one person could no
    longer request a bank detail change and approve it (lab 2's R-13).
  - The user made by hand in the console had no HR record, so the script could never act on it:
    the report found it, and a person disabled it.
  - CIS Controls v8.1 safeguard 6.8 (role-based access control) is in implementation group 3, above
    the group 1 baseline lab 1 chose.
- **The deliverable.** The [scripts](./tools/), the [Compose file](./docker-compose.yml), the
  [role catalogue](./role-catalogue.md), the [HR file](./data/hr-export.csv) and the
  [2026-Q4 review](./reviews/2026-Q4/summary.md).

## 📖 Context

SigKollect is invented, and so is everyone in it: a Lagos payments company of about 150 people
with merchants in Nigeria and the EU. [Lab 1](../sigkollect-governance/analysis.md) gave it a
governance pack and [lab 2](../sigkollect-risk/analysis.md) a risk register. The brief describes
identity today in two sentences: IT "creates accounts on request in Slack. No reviews", and the
HR system "records joiners and leavers. IT is not always told".

In a real company the same pattern runs without a laptop: the HR system is the source of record,
the identity provider (Entra ID, Okta, or self-hosted Keycloak) syncs from it on a schedule and
provisions applications through SCIM, and access reviews run as campaigns in a governance tool.
Microsoft documents this for Entra ID as HR-driven provisioning from Workday or SuccessFactors.
This lab builds each part by hand against the Keycloak Admin REST API, so every decision the
products make for you (disable or delete, when access ends, what a mover loses) is made in the
open.

Lab 3 has two milestones. This one covers the lifecycle: roles, the HR file, Keycloak, joiners,
movers and leavers, dormant and orphaned accounts, and the access review. Milestone 2 covers
segregation of duties, privileged access, MFA and session policies.

<p align="center"><img src="./images/cover.png" alt="The jml.py apply run on 2 December 2026 (a mover gains ROLE-COMPLIANCE and loses ROLE-OPS-LEAD, a leaver is disabled, one HR row is flagged and one orphan reported, three changes made by the service account), with Keycloak's admin events below it: a role mapping DELETE by the service account and a user UPDATE by the bootstrap admin." width="720"></p>

## ⚙️ Action

I ran the lab as a set of logged decisions, as in labs 1 and 2. An AI assistant set out the options
for each decision; at my request it drafted the role catalogue and the HR file's columns, generated
the 43 fictional staff, and wrote the four scripts, explaining each part that teaches a security
concept. I answered the drafts' open questions and made every decision. The console work was mine:
both service-account clients, the `employee_id` attribute, the scope and role the API turned out to
need, the hand-made user, the HR edits for a mover and a leaver, and every command. The review
decisions were mine, with the assistant helping fill in the sheets.

1. **Role catalogue.** Top-down role engineering on the NIST RBAC model: roles from job functions
   and lab 2's asset inventory, not mined from current access, because current access is the
   problem. 15 roles, each with one owner and access levels per system (use, read, write, approve,
   admin); 7 are privileged. Being an executive grants no access, and no owner holds a role they
   approve. Four pairs of roles that one person must not hold together are listed for milestone 2.
2. **HR file.** 13 columns; the script trusts five (`employee_id`, `roles`, `start_date`,
   `end_date`, `status`). One row per person. Access ends at the end of the last day; `status` =
   `left` cuts it the same day. Personal identifiers and personal email are left out of the export.
   43 fictional rows plant the cases: a future joiner, a contractor, a suspended agent, two past
   leavers, and a leaver whose status still says active.
3. **Keycloak.** `start` (production mode), port bound to 127.0.0.1, images pinned by digest, the
   database on an internal network with no published port, secrets in a gitignored `.env`.
   Brute-force detection with a temporary lockout after 5 failures, a 12-character password policy,
   sign-in and admin events with details. Checked from outside: the database port is closed from the
   host, 8080 is closed on the LAN address, the database container has no internet, and a secret
   scan finds secrets only in `.env`.
4. **Three ways in.** A realm import, generated from the catalogue, made the realm and roles. I used
   the console to inspect them and created one user by hand. The API script then loaded the HR file.
   The build script rejects `${` in any cell, because Keycloak expands `${NAME}` in an imported file
   from any environment variable.
5. **Service accounts.** `sigkollect-jml` changes users only (`manage-users`, `view-users`,
   `query-users`, and `view-realm` to read role IDs). `sigkollect-reports` only reads users and
   events. Tested: listing users 200; changing realm settings, creating a client and reading the
   master realm 403.
6. **Joiners, movers and leavers.** `jml.py`, a dry run unless `--apply`. Five rules in order decide
   each account's state; the safer reading wins when columns disagree. Movers lose roles as well as
   gain them. Leavers are disabled, never deleted. A disabled account keeps its roles, a leaver's
   as the record of what they held and a suspended person's for the return; when an account is
   enabled again, its roles are corrected first and it is enabled last. Orphans and username clashes
   are reported, not fixed.
7. **Dormant and orphaned accounts.** `access-report.py`, read-only: no sign-in for more than 45
   days (CIS v8.1 safeguard 5.3), no `employee_id` or one HR does not list, and leavers still
   enabled. Last sign-in comes from `LOGIN` events, because Keycloak keeps no last-login field, and
   the report warns if events expire before 45 days.
8. **Access review.** `access-review.py prepare` writes one CSV sheet per role owner; `check` stops
   on blank decisions, missing reasons for a remove or a privileged keep, and self-reviews (an
   owner's own row goes to their manager). It takes the privileged flag and the owner from the
   catalogue, not from the editable sheet, and compares the sheets with `manifest.csv`, the list of
   rows `prepare` wrote, so a deleted, copied or moved row fails the review. A removal for someone in
   the HR file goes through that file and the next JML run; an account with no HR row is disabled by
   hand in the console, because the script never acts on it. A code review led to the manifest check after the 2026-Q4 review,
   so that quarter's manifest was built afterwards from the committed sheets.

![How jml.py reads one HR row: five rules in order, first match wins. Status left, end date passed, suspended, start date in the future, and otherwise active. The example is SK-0042, whose end date has passed while status still says active: a leaver, no account made, and the row flagged for HR.](./images/jml-rules.svg)

## ✅ Result

| Run | Date | Result |
|---|---|---|
| First JML run | 2 December 2026 | 38 accounts created; 5 rows got none (1 future joiner, 1 suspended, 3 leavers); 1 HR row flagged; 1 orphan |
| JML after HR edits | 2 December 2026 | The mover gained the compliance role and lost the team lead role; the leaver was disabled |
| Access report | 2 December 2026 | 1 orphan, 0 dormant, 0 leavers still enabled |
| Access report, `--today 2027-01-17` | 46 days on | Every enabled account dormant, including the one that had signed in on day one |
| Access review 2026-Q4 | 3 December 2026 | 9 sheets, 38 rows, 36 keep, 2 remove, 0 problems |
| JML after the review | 3 December 2026 | One role removed through the HR file; then "No changes" |

![The 2026-Q4 access review: prepare writes 9 sheets with 38 rows; owners decide keep or remove with reasons; check finds 0 problems, 36 keep and 2 remove. SK-0025's payout approver role is removed through the HR file and the JML run, logged as the service account. temp.contractor, with no HR record, is disabled by hand, logged as the bootstrap admin.](./images/review-loop.svg)

**The audience check.** With the service account set up, every Admin API call returned 401, and
the debug log said `Expected audience not available in the token`. Keycloak's upgrading guide for
26.8.2 says custom service accounts need the `kc-admin-api` client scope. Adding it as a default
scope put the realm's admin URL in the token's `aud`, and the calls went through. A patch release
changed what a working integration needs, which is a reason to pin versions and test each upgrade.

**The two removals.** The review kept 36 rows and removed 2, and they took different paths. SK-0025,
a support team lead, also held the payout approver role: the request-and-approve pair behind lab 2's
R-13. HR removed it from the `roles` cell and the next JML run took it away. `temp.contractor`,
made by hand in the console, held production admin and had no HR row, so the script could never
act on it; it was disabled by hand. Removing SK-0025's role in the console instead would have
lasted until the next JML run put it back.

**The event dependency.** The dormant check is only as good as the event retention. Keycloak keeps
no last sign-in on the user, so an event store that expires in 30 days makes a person who signed in
40 days ago look dormant. The report reads the realm's expiry and says so.

## 🔧 What I got wrong and fixed

- **The service account had no audience.** Fixed with the `kc-admin-api` scope (above). The shortcut,
  the bootstrap admin's password, would have worked and been worse: full control of
  every realm, and every change logged as one shared account.
- **Role mappings by name returned 404.** Keycloak assigns a realm role by its ID, and reading IDs
  needs `view-realm`. Adding that read-only role was chosen over hard-coding IDs into the import file,
  which would also have needed a wipe that deleted the hand-made user.
- **The first review reasons claimed facts the data did not hold**, such as which repositories a
  person worked on. A review reason is evidence: every reason was rewritten to say only what the HR
  file and the catalogue support.
- **"Never signed in" said nothing in this review**, because every account was created the day
  before. In a real review an unused privileged account is a reason to remove; here that rule could
  not be tested, and the summary says so.

## 🧠 What this demonstrates

Identity lifecycle as a control with a source of truth: the HR file decides and Keycloak follows.
For an active person, a catalogue role (a `ROLE-*` realm role) changed anywhere else is put back on
the next run, and an account HR says should be disabled is disabled again if someone re-enables it.
A suspended person or a leaver keeps the role mappings they had until they are enabled again, and
orphan accounts and accounts with an invalid HR row are reported, never changed. It shows least
privilege applied to the automation itself (two service accounts, each tested for what it cannot do), the difference between
disabling and deleting for the audit trail, why a mover check must remove as well as add, and an
access review that produces removals rather than signatures. It feeds milestone 2: the conflict
check for the four role pairs, privileged access with break-glass and time-limited elevation, and
MFA.

## ⚠️ Limits

- SigKollect, its people and its HR data are invented. Nothing here is client work.
- Keycloak serves plain HTTP on 127.0.0.1 only. A real deployment terminates TLS.
- The bootstrap admin is still in use, "Full scope allowed" is on for `sigkollect-jml`, new users get
  the default roles including `offline_access`, and nobody has MFA. Milestone 2 covers these.
- Events never expire, which keeps the dormant check honest and lets storage grow without limit.
- Whether a disabled user's existing sessions and tokens end at once was not tested.
- The JML script compares `ROLE-*` realm roles and the enabled state only. A realm role outside that
  pattern (one made by hand as `finance-admin`, say), a client role, a group membership or a name or
  email change in the HR file is not picked up, and stays after a run.
- No SigKollect application reads the roles, so the catalogue's access levels are a design, not an
  enforced control. The HR file is a CSV, not an HR system, and nothing runs the script on a
  schedule.
- The milestone 2 conflict check does not exist yet; the review found the request-and-approve pair
  by reading, not by rule.

## 📂 Source materials

Run everything from this folder. The scripts and the docs say `lab3-iam/`, the folder's name in the
private workspace; here it is `labs/sigkollect-iam/`.

```bash
cp .env.example .env                 # replace each change-me: openssl rand -base64 24
python3 tools/build-realm.py         # role-catalogue.md -> realm/sigkollect-realm.json
docker compose up -d                 # first start imports the realm
```

Then, in the admin console (<http://localhost:8080/admin/>), realm `sigkollect`, before the first
run of any script:

1. **Declare `employee_id`** in Realm settings > User profile: an attribute that only admins can view
   and edit. Keycloak stores only the attributes its user profile declares, so without this step the
   script's `employee_id` is dropped and no account links to its HR row (D-96).
2. **Create two confidential clients**, `sigkollect-jml` and `sigkollect-reports`, each with client
   authentication and service accounts on.
3. **Give each service account only its `realm-management` roles**: `manage-users`, `view-users` and
   `view-realm` for `sigkollect-jml` (D-96, D-97); `view-users` and `view-events` for
   `sigkollect-reports` (D-98).
4. **Add the `kc-admin-api` client scope** to both clients as a Default scope. Keycloak 26.8.2
   refuses Admin API tokens without it (401, "Expected audience not available in the token", D-97).
5. Copy each client's secret from its Credentials tab into `.env`.

Then run `python3 tools/jml.py` (dry run) and `python3 tools/jml.py --apply`.

- [`docker-compose.yml`](./docker-compose.yml) and [`.env.example`](./.env.example): Keycloak and
  PostgreSQL, pinned by digest.
- [`role-catalogue.md`](./role-catalogue.md) and [`hr-columns.md`](./hr-columns.md): the roles and
  the HR file's design.
- [`data/hr-export.csv`](./data/hr-export.csv): the 43 fictional staff, after the mover, the leaver
  and the review edit.
- [`realm/sigkollect-realm.json`](./realm/sigkollect-realm.json): generated by
  [`tools/build-realm.py`](./tools/build-realm.py).
- [`tools/jml.py`](./tools/jml.py), [`tools/access-report.py`](./tools/access-report.py) and
  [`tools/access-review.py`](./tools/access-review.py): Python 3, standard library only.
- [`reviews/2026-Q4/`](./reviews/2026-Q4/): the nine filled sheets, the manifest and the summary.
- [`CLAUDE.md`](./CLAUDE.md): the learning-mode rules I set for the AI assistant across this
  programme.

D-numbers in the files refer to the decision log in the private SigKollect workspace.
