# Identity and access playbook: from the SigKollect lab to a real company

This playbook takes what the SigKollect identity lab built by hand in Keycloak and sets it against
how a company runs the same controls with Microsoft Entra ID. It covers who approves what, the
do's and don'ts, the principles behind them, and the lessons the lab taught. The lab itself is in
[analysis.md](./analysis.md) and on two lab pages:
[joiners, movers and leavers](https://lawaloyinlola.com/security/labs/sigkollect-joiners-movers-leavers)
and [privileged access and MFA](https://lawaloyinlola.com/security/labs/sigkollect-privileged-access).

SigKollect is a fictional payments company. The Entra statements below come from Microsoft Learn,
read on 8 December 2026; the sources are listed at the end. Licences change, so check the current
page before you plan a purchase.

## The lab in one table

| Control | What the lab built | Evidence |
|---|---|---|
| Source of truth | An HR file decides every account; `jml.py` makes Keycloak match it, dry run by default | Milestone 1, D-93 to D-100 |
| Least privilege for automation | Two service accounts: one changes users, one only reads | D-96, D-98 |
| Dormant and orphaned accounts | A report against the 45-day rule in CIS Controls v8.1 safeguard 5.3 | Milestone 1 |
| Access review | One sheet per role owner, a checker, removals through the HR file | 2026-Q4 review |
| Segregation of duties | Three role pairs blocked by the sync and found by a read-only check; exceptions are risk acceptances of at most 90 days | D-104 to D-106 |
| Break-glass | One server admin, password in a separate vault, master realm events on | D-107, D-108 |
| Admin accounts | `adm.` accounts for the two IT admins, issued from HR data, no standing rights | D-108, D-109 |
| Just-in-time elevation | CTO approval in a file, at most 4 hours, removed by a job every 15 minutes | D-110, D-111, D-117 |
| MFA and sessions | An authenticator for every account; 8-hour sign-in ceiling | D-112 |
| Admin step-up | Password and passkey on the admin console, asked again after 10 minutes | D-113 to D-115 |
| Attribute rule | Keycloak Authorization Services denies a contractor the customer data an employee in the same role may read (a decision; no app enforces it yet) | D-116 |
| Built-in clients | Password grants switched off on `admin-cli`, which bypassed MFA and the admin step-up | D-121 |

The decision numbers refer to the programme's decision log, which records the options, the choice
and the reason for each.

## How a real company runs it

### The flow, and who approves what

| Event | What starts it | Who approves | What the platform does |
|---|---|---|---|
| Joiner | HR records a hire | The hiring manager, through the HR record | HR-driven provisioning creates the account; lifecycle workflows run joiner tasks, such as a temporary password and a welcome email |
| Mover | HR records a change of job | The new manager; the role owner for any privileged role | The account is updated; access from the old job is removed, not kept |
| Leaver | HR records an end date or a dismissal | Nobody: the HR record is the decision | The account is disabled on the last day, or at once for a dismissal; revoking open sessions is a separate step to check |
| Access request | A person asks for an access package | The role owner or manager, as the package's policy says | Entitlement management assigns it, with an end date where the policy sets one |
| Conflicting access | A request that completes a forbidden pair | A role owner within the risk appetite, the board above it | Separation of duties settings refuse the request; an exception is a time-limited, reviewed assignment |
| Admin work | An eligible admin activates a role | The role's approver, for example the CTO | PIM activates the role for a set time, with MFA and a justification, then ends it |
| Emergency | Every normal admin path has failed | Used by an authorised person; reviewed afterwards | Emergency access accounts sign in; every sign-in alerts |
| Quarterly review | The schedule | Role owners, not line managers | Access reviews collect each reviewer's decision, on a recurring schedule |

The privileged part of that table is the one most often done by hand, so here it is as a flow.
The emergency path on the right is the only way to admin power without an approval, which is why
every use of it raises an alert and a review.

```mermaid
flowchart TD
    A["Admin needs to change something"] --> B{"Normal admin path works?"}
    B -- yes --> C["Request: who, which profile, why, window of at most 4 hours"]
    C --> D{"Role owner approves? (the CTO here)"}
    D -- no --> X["No access"]
    D -- yes --> E["Grant for the window, with MFA (PIM activation in Entra)"]
    E --> F["Work in the admin console; re-sign-in after 10 idle minutes"]
    F --> G["Window ends"]
    G --> H["Rights removed automatically (PIM itself, or the lab's job within 15 minutes)"]
    B -- no --> I["Break-glass account, from its separate store"]
    I --> J["Sign-in alert to the security team"]
    J --> K["Post-use review: was it a real emergency, what changed"]
```

### Lab to Entra

| In this lab | In Microsoft Entra ID |
|---|---|
| `hr-export.csv` and `jml.py` | HR-driven provisioning from Workday or SuccessFactors, with lifecycle workflows for joiner, mover and leaver tasks (Entra ID Governance or Entra Suite licence) |
| Role catalogue and realm roles | App roles and groups, handed out through access packages in entitlement management |
| `sod-matrix.csv` and the block in `jml.py` | Separation of duties on an access package: incompatible access packages and incompatible groups (Entra ID P2 or ID Governance) |
| `sod-exceptions.csv` | A separate access package for the overlapping access, with a shorter expiry and more frequent reviews, as Microsoft suggests for overrides |
| `adm.` accounts and `elevate.py` | Privileged Identity Management: eligible roles, activation with approval, MFA and a justification, time-bound assignments |
| The 15-minute expiry job | PIM ends the activation itself at the end of its duration |
| `breakglass` | Two or more cloud-only emergency access accounts, permanently active, with phishing-resistant sign-in |
| Realm browser flow with OTP required | Conditional Access requiring MFA, or an authentication strength, for all users |
| Session limits and the console step-up | Conditional Access sign-in frequency for admin portals, or reauthentication on PIM activation |
| `customer-data-api` and its attribute policy | Attribute-based rules in the application, or app roles granted through access packages scoped by attributes |
| `access-review.py` | Access reviews, recurring, with role owners as reviewers |

### What Microsoft's guidance adds that the lab does not have

- **Two emergency accounts, not one.** Microsoft recommends at least two, cloud-only, with
  phishing-resistant sign-in that differs from the normal admin accounts, excluded from Conditional
  Access policies that block or restrict sign-in, alerting on every sign-in, and tested at least
  every 90 days.
- **Re-prompting has a cost.** Microsoft's session lifetime guidance warns that users asked for
  credentials too often learn to type them into any prompt, and that requiring reauthentication
  every time can cause MFA fatigue. Use short sign-in frequency for admin portals and sensitive
  apps only.
- **Separation of duties is one-directional per setting.** Marking package A incompatible with B
  does not mark B incompatible with A; you set both.

## Principles

- **Least privilege.** Each person, admin and service account holds only what the current task
  needs. In the lab, the sync account cannot change admin roles, and the report account cannot
  change anything.
- **Segregation of duties.** No one person can complete a sensitive process alone, such as
  requesting and approving a bank detail change. Block it where access is granted, and detect it
  where access already exists.
- **Just-in-time access.** Privilege is granted for an approved window and taken away after it. In
  the lab the removal comes at the expiry job's next run, up to 15 minutes later, or later still if
  the laptop slept through it. A stolen admin account outside that time has nothing to use.
- **Deny by default.** No rule means no access. Keycloak's new authorization client allowed
  everything until its default permission was deleted.
- **Defence in depth on sign-in.** MFA for all, phishing-resistant MFA and a shorter re-prompt for
  admins, and a minimum authentication level enforced by the server, not requested by the page.
- **Attributes on top of roles.** Roles say what a job needs; attributes such as employment type
  decide who may hold that role with sensitive data.
- **Evidence over claims.** Every control has a test that shows it working, and a log that names
  who did each change.

## Do's and don'ts

**Do**

- Let one source of truth decide who has an account, and make the identity provider match it.
- Disable leavers on the day, and keep the account and its log until retention ends.
- Give every admin a separate account with no standing rights, and grant rights for a window.
- Make the end of an elevation automatic, and test it with nobody watching.
- Require MFA for every account, and phishing-resistant MFA (a passkey) for admins.
- Keep break-glass credentials in a separate store, and alert on every break-glass sign-in.
- Run the verify step for each control: leave the console idle past its limit and click.
- Write approvals in the approver's name, for one stated task.
- Treat a segregation of duties exception as a risk acceptance with an end date.
- Make a new policy engine deny by default, and check what it does when no rule matches.
- Switch off password grants on every client that does not need them, built-in ones included.

**Don't**

- Don't run daily admin work as the bootstrap or server admin.
- Don't trust a setting because the console shows it saved; test the behaviour.
- Don't give an unattended job a secret that can grant access. If it must hold one, as the expiry
  job here does, say plainly that the limit is in the script, not in the server.
- Don't put a password and its second factor in the same vault.
- Don't let users edit the attributes your access rules read.
- Don't keep two copies of one approval; an ambiguous approval should grant nothing.
- Don't edit an HR or approval CSV in a spreadsheet app; it rewrites dates and line endings.
- Don't use one elevation for a task its approval did not name.

## Lessons the lab taught

1. **A session limit can do nothing.** The admin console's 10-minute idle limit was saved and shown,
   and an idle console still signed back in, because the 30-minute realm session re-issued it
   through the Cookie step. Only a step-up flow with a maximum age closed it.
2. **Removing a privilege needs as much power as granting it.** The everyday sync account was
   refused both ways, so the expiry job holds realm admin. The script lets only `expire` read the
   stored secret, but that is a rule in the script, not in Keycloak: anything that runs as the same
   macOS user can read the Keychain item and call the Admin API with full power. A real boundary
   needs a separately scoped identity, or a service that only ever removes.
3. **An end time is only real if something enforces it.** The scheduled job removed rights
   12 minutes after a window ended, with nobody present. The worst case is the window plus the
   schedule interval, and only while the job runs: if the laptop sleeps through the end of a
   window, the rights stay until its next run. That is the honest answer to an auditor.
4. **The first fix can be too strict.** Removing the Cookie step made the console ask on every
   reload, which teaches admins to avoid reloading. The kept fix asks only after 10 minutes.
5. **Validation protects you from your own tools.** A spreadsheet save rewrote every date in the HR
   file. The sync rejected the rows instead of acting on misread dates.
6. **Defaults are not secure.** The bootstrap admin, the optional MFA in the default browser flow
   and the allow-all default permission all had to be removed or changed by hand.
7. **Purpose matters as much as time.** An elevation used for a task its approval did not name was
   valid by the clock and still an audit finding.
8. **Where a factor is stored is part of the control.** The passkey went to Apple Passwords and the
   password stayed in Bitwarden, so one opened vault does not give both factors.
9. **Built-in clients are part of the attack surface.** Keycloak's `admin-cli` accepted passwords
   directly, through a flow that asks for a code only from enrolled users, which went around the
   MFA rule and the admin step-up. A code review found it; switching it off closed both.
10. **Put a claim where every caller gets it.** A mapper on one client made the tests pass and
    would have failed every real staff app.

## After a wipe

The Source materials section of [analysis.md](./analysis.md) runs the set-up. A wipe (`docker compose down -v`) loses what the realm import
file does not hold, so after a fresh start:

1. **Before the first start**, choose the realm source. `realm/` must hold one file only, because
   Keycloak imports every file in it. The import runs only when the realm does not exist yet, which
   is the case after a wipe; on a running realm it is skipped, and the flows, session limits and user
   profile have to be set by hand instead. Either keep the generated `sigkollect-realm.json` and redo the
   console steps by hand, or replace it with `exports/sigkollect-realm-export-2026-12-08.json`,
   which holds the flows, session limits, user profile and clients. The export has no client
   secrets, so Keycloak generates new ones on import. Not yet tested here.
2. Create a temporary admin with Keycloak stopped: `docker compose up -d postgres`, then
   `docker compose run --rm keycloak bootstrap-admin user`, which uses the Compose file's database
   settings and prompts for the account. Start Keycloak (`docker compose up -d`), recreate
   `breakglass`, check that it signs in, and delete the temporary admin. Written from Keycloak's
   guide; not yet tested here.
3. In the master realm, turn on user and admin events again, and sign in once as `breakglass` to
   check that the sign-in is recorded.
4. Check the `sigkollect` realm against the export: the browser flow is `sigkollect browser`, SSO
   Session Max is 8 hours, `security-admin-console` uses `sigkollect admin step-up`, `admin-cli`
   has direct access grants off, and the staff-facing clients carry the `employment-type` scope.
5. Copy each client's new secret into `.env` and Bitwarden, and replace the Keychain item:
   `security add-generic-password -U -s sigkollect-elevate -a expire -T /usr/bin/security -w`
   (it prompts for the secret; `-U` updates the existing item).
6. From this folder, reload the launchd expiry job before anyone is elevated, so no elevation
   runs without its removal. The job runs once at load. The check below waits up to 60 seconds
   (one run takes a few seconds for this realm) for an `Expiry:` line written after the reload,
   and prints `OK` or `STOP`. On `STOP`, fix the job before step 7:

   ```bash
   mkdir -p logs
   launchctl bootout gui/$(id -u)/com.sigkollect.elevate-expire 2>/dev/null
   touch logs/.reload-mark
   result="STOP: launchctl could not load the job"
   if launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.sigkollect.elevate-expire.plist; then
     result="STOP: no Expiry line after the reload within 60 seconds"
     for i in $(seq 30); do
       if [ logs/elevate-expire.log -nt logs/.reload-mark ] &&
          last=$(tail -1 logs/elevate-expire.log) && [[ $last == *Expiry:* ]]; then
         [[ $last == *FAILED* ]] && result="STOP: $last" || result="OK: $last"
         break
       fi
       sleep 2
     done
   fi
   echo "$result"
   ```

7. Run `python3 tools/jml.py --apply` to recreate the accounts. They have no
   password. `breakglass` sets a one-time temporary password for the two `adm.` accounts, since no
   admin can sign in yet; after that an admin, under a `users` elevation, does the same for each
   person who needs to sign in. Each password is handed over in person. Each owner sets their own password at
   first sign-in and then enrols MFA again; admins also register their passkeys again (D-109).

## Sources

- Microsoft Learn, "What is Privileged Identity Management?" (Entra ID Governance).
- Microsoft Learn, "What are lifecycle workflows?" (Entra ID Governance).
- Microsoft Learn, "Configure separation of duties for an access package in entitlement management".
- Microsoft Learn, "Manage emergency access admin accounts" (Entra ID).
- Microsoft Learn, "Conditional Access adaptive session lifetime policies".
- Microsoft Learn, "What are access reviews?" (Entra ID Governance).
- Keycloak Server Administration Guide and Authorization Services guide, read 2026-12-07.
