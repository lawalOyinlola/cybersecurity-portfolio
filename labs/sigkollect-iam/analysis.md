# Identity and access for a fictional payments company: SigKollect

The third lab in the SigKollect programme, in two milestones. Milestone 1 puts the fictional company's identities in
Keycloak and lets one HR file decide every account: 15 roles from job functions, 43 fictional staff,
a joiners, movers and leavers script that runs on a least-privilege service account, a dormant and
orphaned account report, and a quarterly access review whose removals go through the HR file. A
role removed in the console comes back on the next run; a role removed in the HR file is gone, and
the admin log names who did each. Milestone 2 adds segregation of duties, a break-glass account,
admin accounts with no standing rights, elevation that the CTO approves and a scheduled job ends,
MFA for every account, a passkey step-up on the admin console, and an attribute rule for which
Keycloak returns deny when a contractor asks for customer data (no application enforces it yet). The [playbook](./playbook.md) sets both against how a company runs
the same controls in Microsoft Entra ID.

## ⏱️ Two-minute view

- **The situation.** SigKollect's IT lead creates accounts on request in Slack, with no reviews, and
  IT is not always told about leavers. [Lab 2](../sigkollect-risk/analysis.md) scored that as three
  risks: leavers keep their access (R-09), access wider than the work needs (R-10), and staff who
  misuse customer data through broad access (R-11).
- **What I built.** Keycloak 26.8.2 and PostgreSQL 18 in Docker Compose, in production mode and on
  the loopback address only; a role catalogue and an HR file; three Python scripts on the Admin REST
  API (lifecycle, report, review); and the 2026-Q4 access review. Milestone 2 added a segregation of
  duties check, admin accounts, a break-glass account, a just-in-time elevation script with a
  15-minute expiry job, MFA and session policies, a step-up flow for the admin console, and one
  attribute-based rule in Keycloak Authorization Services.
- **The key findings.**
  - Keycloak 26.8.2, a patch release, refused every Admin API call from the custom service account
    with a 401 until the account's tokens carried the `kc-admin-api` scope.
  - The review removed a payout approver role from a support team lead, so one person could no
    longer request a bank detail change and approve it (lab 2's R-13).
  - The user made by hand in the console had no HR record, so the script could never act on it:
    the report found it, and a person disabled it.
  - CIS Controls v8.1 safeguard 6.8 (role-based access control) is in implementation group 3, above
    the group 1 baseline lab 1 chose.
  - Milestone 2: the admin console's 10-minute idle limit was saved and did nothing, because the
    30-minute realm session signed the console back in. A step-up flow with a 10-minute maximum age
    fixed it.
  - Milestone 2: the low-power sync account was refused both when adding and when removing an admin
    role, so the expiry job has to hold realm admin (see Limits for what that costs).
  - Milestone 2: with nobody watching, the job removed an elevation 12 minutes after its window
    ended.
  - Milestone 2: a code review found the built-in `admin-cli` client accepting passwords directly,
    around both the MFA rule and the admin step-up; its direct grants are now off.
- **The deliverable.** The [scripts](./tools/), the [Compose file](./docker-compose.yml), the
  [role catalogue](./role-catalogue.md), the [HR file](./data/hr-export.csv) and the
  [2026-Q4 review](./reviews/2026-Q4/summary.md); for milestone 2 the
  [SoD matrix](./sod-matrix.csv), the [approvals](./elevations.csv), the
  [realm export](./exports/sigkollect-realm-export-2026-12-08.json) and the [playbook](./playbook.md).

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

Lab 3 has two milestones. Milestone 1 covers the lifecycle: roles, the HR file, Keycloak, joiners,
movers and leavers, dormant and orphaned accounts, and the access review. Milestone 2, after the
milestone 1 sections below, covers segregation of duties, privileged access, MFA and session
policies, and an attribute-based rule.

<p align="center"><img src="./images/cover.png" alt="The jml.py apply run on 2 December 2026 (a mover gains ROLE-COMPLIANCE and loses ROLE-OPS-LEAD, a leaver is disabled, one HR row is flagged and one orphan reported, three changes made by the service account), with Keycloak's admin events below it: a role mapping DELETE by the service account and a user UPDATE by the bootstrap admin." width="720"></p>

## ⚙️ Milestone 1: action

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

## ✅ Milestone 1: result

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

## 🔧 Milestone 1: what I got wrong and fixed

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

## 🧠 What milestone 1 demonstrates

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

## 🔐 Milestone 2: privileged access, MFA and the attribute rule

<p align="center"><img src="./images/milestone-2-cover.png" alt="Grace Etim's admin console under an approved elevation, showing only Users, Groups and Events, with the expiry job's log over its lower right corner: runs at 09:07, 09:22 and 09:37 clear nothing, then REMOVED adm.grace.etim: manage-users, view-events, view-users (no approval in force), and the 09:52 run reports 1 admin account cleared." width="720"></p>

### Action

The same way of working as milestone 1: an AI assistant set out the options and wrote the scripts;
I made every decision (D-104 to D-117), wrote the conflict reasons and the HR rows, did the console
work, ran every command and wrote every approval. When the assistant tried to add an approval to
the file itself, the tool that guards its actions blocked it: approvals are written by the approver.

1. **Segregation of duties.** [`sod-matrix.csv`](./sod-matrix.csv) holds three pairs Keycloak can
   see (payout request with payout approval, IT admin with HR admin, IT admin with security) and one
   enforced in GitHub. `jml.py` withholds the role that would complete a pair (preventive);
   [`tools/sod-check.py`](./tools/sod-check.py) lists pairs already held and exits 1 (detective). An
   exception in [`sod-exceptions.csv`](./sod-exceptions.csv) is a risk acceptance: a role owner within
   the appetite, the board above it, never self-approved, at most 90 days.
2. **Break-glass.** One master-realm account for server administration, its password in a separate
   vault (it started in `.env` and was moved), and the master realm's event log switched on. The
   bootstrap admin was deleted after the rest was tested, and its variables removed from the Compose
   file.
3. **Admin accounts.** [`admin-accounts.csv`](./admin-accounts.csv) lists the two IT admins. `jml.py`
   creates each `adm.` account linked to the person's employee ID, with no role, no password, and
   required password and authenticator set-up; it disables it with the person.
4. **Just-in-time elevation.** [`elevations.csv`](./elevations.csv) holds the CTO's approvals: who,
   a profile (`users` or `realm`), why, a reference and a window of at most 4 hours.
   [`tools/elevate.py`](./tools/elevate.py) checks every row, grants inside the window and removes
   outside it; admin roles on other accounts are reported, not removed. The elevation client holds
   `realm-admin` because the `realm` profile grants it: a client with only `manage-users` was refused
   both ways in the D-110 test. A launchd job
   ([template](./tools/launchd/com.sigkollect.elevate-expire.plist)) runs the expiry every 15
   minutes with the secret from the macOS Keychain; `grant` refuses the Keychain. That refusal is a
   rule in the script, not in Keycloak: the secret holds realm admin, and anything running as the
   same macOS user can read the Keychain item (D-120). A repeated request ID grants nothing
   (D-117).
5. **MFA and sessions.** A copy of the browser flow with the second factor required for every
   account; 30 idle minutes and 8 hours at most for a sign-in.
6. **Admin console step-up.** Its own flow, set as an override on `security-admin-console`: the
   Cookie step, then level 1 (password) and level 2 (a passkey), each valid for 600 seconds; level 2
   as the client's default and minimum. Client sessions: 10 idle minutes, 1 hour at most.
7. **Attribute rule.** `jml.py` copies `employment_type` from HR onto each account (admin-only, in
   the user profile). The client `customer-data-api` holds a role policy and a regex policy on the
   token's `employment_type`, joined by one unanimous permission; the default allow-all resource,
   policy and permission were deleted. The claim comes from the `employment-type` client scope.
8. **Built-in clients.** Direct access grants switched off on `admin-cli` (D-121).

### Result

| Test | Date | Result |
|---|---|---|
| SoD on a scratch copy | 3 December 2026 | A joiner asking for IT admin and HR admin got neither; a valid 14-day exception let the payout pair through; six invalid exceptions ignored with reasons; live check: no conflicts |
| Admin accounts | 4 December 2026 | Two `adm.` accounts; first sign-in asked for an authenticator, then a password; the console refused them without an elevation |
| EL-2, granted by hand | 5 December 2026 | Grace's console went from refused to Users, Groups and Events only |
| EL-3, nobody watching | 7 December 2026 | Window 09:30 to 09:40; the 09:37 run kept the roles, the 09:52 run removed them |
| MFA for all | 7 December 2026 | A staff account with no authenticator was stopped at set-up until it enrolled |
| Console idle test | 7 December 2026 | Shared flow: no prompt after the 10-minute limit. Step-up flow: reloads in the window passed, 13 idle minutes later the password page |
| Attribute rule | 7 December 2026 | Employee agent permit; contractor agent with the same role deny (attribute); employee engineer deny (role) |

![The EL-3 window on 7 December 2026: granted at 09:30, approved until 09:40, the 09:22 and 09:37 job runs clear nothing, and the 09:52 run removes the three roles, 12 minutes after the window. While the job runs, the longest elevation is the 4-hour limit plus 15 minutes; a missed run leaves the roles longer.](./images/elevation-window.svg)

![Three versions of the admin console's sign-in: the shared flow signed back in silently after the idle limit; a flow without the Cookie step asked on every reload; the kept step-up flow lets reloads within 600 seconds pass and asks again after.](./images/console-sign-in.svg)

### What I got wrong and fixed

- **My first approval had the wrong time zone.** A `+01:00` window on a Mac set to UTC had already
  ended, and the script refused it.
- **The admin account's last name "Nnaji (admin)" was refused** by Keycloak's person-name check;
  the account now keeps the person's own name.
- **The first console fix was too strict.** Without the Cookie step every reload asked for the
  password and code; the step-up flow asks only after 10 minutes.
- **A spreadsheet save rewrote every date** in the HR file. The sync rejected the rows; the dates
  went back and the diff showed one new row.
- **An approval was used for a task it did not name** (a user profile change under the passkey
  elevation). Valid by the clock, recorded as an audit finding.
- **The grant command ran twice** and wrote two copies of one approval; `elevate.py` now refuses
  both until the file is fixed.
- **A code review found a bypass.** The built-in `admin-cli` client accepted passwords directly,
  through a flow that asks for a code only from enrolled users: a password alone for anyone not yet
  enrolled, and an Admin API token without the passkey for an elevated admin. Its direct grants are
  now off; the same request answers `unauthorized_client` (D-121).
- **The token mapper sat on one client.** The tests passed, but a token from any real staff app would
  have lacked `employment_type`. It now lives in the `employment-type` client scope, added to the
  clients by hand, because a realm default reaches only new clients (D-121).
- **I overstated the expiry job.** "It can take power away but never hand it out" is true of the
  script, not of the secret it reads. Corrected after the same review (D-120).

### What milestone 2 demonstrates

Privileged access as a control with an end: no standing admin rights, approval by a named owner,
a window, and removal that happens with nobody present, with the worst case stated. Segregation of
duties enforced where access is granted and detected where it already exists. Authentication
controls tested by their behaviour, not their settings, including a session limit that only worked
after the sign-in flow changed. And attribute-based access on top of roles, where one fact from HR
separates two people in the same job.

## ⚠️ Limits

- SigKollect, its people and its HR data are invented. Nothing here is client work.
- Keycloak serves plain HTTP on 127.0.0.1 only. A real deployment terminates TLS.
- "Full scope allowed" is on for `sigkollect-jml`, and new users get the default roles, including
  `offline_access`. (The bootstrap admin and the missing MFA from milestone 1 are fixed in
  milestone 2.)
- Events never expire, which keeps the dormant check honest and lets storage grow without limit.
- The JML script compares `ROLE-*` realm roles and the enabled state only. A realm role outside that
  pattern (one made by hand as `finance-admin`, say), a client role, a group membership or a name or
  email change in the HR file is not picked up, and stays after a run.
- No SigKollect application reads the roles, so the catalogue's access levels are a design, not an
  enforced control. The HR file is a CSV, not an HR system, and nothing runs the script on a
  schedule.
- Elevation approvals are rows in a CSV: nothing proves the CTO wrote them. The expiry job runs on a
  laptop and does not run while it sleeps, so an elevation can outlast its window by more than 15
  minutes. The realm admin secret it uses sits in that laptop's Keychain, readable by anything that
  runs as the same user: the expire-only rule is a script convention, not a security boundary.
- Not tested: whether a disabled user's sessions and tokens end at once, and whether a token issued
  before a role is removed keeps working until it expires (5 minutes here).
- Only one admin has registered a passkey, and the WebAuthn policy does not require user
  verification.
- `customer-data-api` makes decisions, but no application asks it for one; Keycloak is the decision
  point only. The break-glass account has no scheduled test and no sign-in alert yet.
- The realm export keeps the flows, limits and clients, but no people, credentials or passkeys.

## 📂 Source materials

Run everything from this folder. The scripts and the docs say `lab3-iam/`, the folder's name in the
private workspace; here it is `labs/sigkollect-iam/`.

```bash
cp .env.example .env                 # replace each change-me: openssl rand -base64 24
python3 tools/build-realm.py         # role-catalogue.md -> realm/sigkollect-realm.json
docker compose up -d postgres        # the database first
docker compose run --rm keycloak bootstrap-admin user   # prompts for a temporary admin
docker compose up -d                 # first start imports the realm
```

The Compose file sets no admin account, so no admin password sits in `.env` (D-111). The
`bootstrap-admin user` command creates a temporary admin in the master realm; Keycloak's guide says
the server must be stopped while it runs, which is why it runs before Keycloak starts. This order is
written from the guide and not yet tested here. Sign in with it, create a permanent admin (the lab's
`breakglass`), check that the permanent account works, then delete the temporary one.

Then, in the admin console (<http://localhost:8080/admin/>), realm `sigkollect`, before the first
run of any script:

1. **Declare `employee_id`** (and, for milestone 2, `employment_type` with the values `employee` and
   `contractor`) in Realm settings > User profile: attributes that only admins can view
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

For milestone 2, the console steps are in order in the decision log (D-107 to D-116) and their
result is in [`exports/sigkollect-realm-export-2026-12-08.json`](./exports/sigkollect-realm-export-2026-12-08.json),
a partial export with the client secrets removed. It sits outside `realm/` because Keycloak imports
every file in that folder on a first start; the playbook's "After a wipe" says how to use it. In short: create `breakglass` in the master realm; declare
`employment_type` in the user profile; create the confidential client `sigkollect-elevate` with
`realm-admin` and the `kc-admin-api` scope; build the two flows and the session limits of steps 5
and 6; and build `customer-data-api`. Store the elevate secret in a password manager, and in the
Keychain for the expiry job. Install and check the job before you need it, including before the
playbook's after-a-wipe steps reload it:

```bash
security add-generic-password -U -s sigkollect-elevate -a expire -T /usr/bin/security -w   # -U replaces an existing item
LAB="$PWD"                           # this folder, as an absolute path
mkdir -p logs                        # launchd writes the log here and does not create the folder
sed "s#__LAB_DIR__#$LAB#g" tools/launchd/com.sigkollect.elevate-expire.plist \
  > ~/Library/LaunchAgents/com.sigkollect.elevate-expire.plist
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.sigkollect.elevate-expire.plist
sleep 5; tail -3 logs/elevate-expire.log   # the newest "Expiry:" line has today's time and no "FAILED"
```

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
- Milestone 2: [`tools/sod.py`](./tools/sod.py), [`tools/sod-check.py`](./tools/sod-check.py),
  [`tools/elevate.py`](./tools/elevate.py), the [launchd template](./tools/launchd/), and the
  [SoD matrix](./sod-matrix.csv), [exceptions](./sod-exceptions.csv),
  [admin accounts](./admin-accounts.csv) and [approvals](./elevations.csv) files.
- [`playbook.md`](./playbook.md): the lab set against Microsoft Entra ID, who approves what, do's and
  don'ts, and the lessons.
- [`CLAUDE.md`](./CLAUDE.md): the learning-mode rules I set for the AI assistant across this
  programme.

D-numbers in the files refer to the decision log in the private SigKollect workspace.
