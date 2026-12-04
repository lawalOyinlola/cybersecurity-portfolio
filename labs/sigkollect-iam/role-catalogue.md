# SigKollect role catalogue

> Drafted by the agent at Lawal's request (D-91), for Lawal's review. The structure follows the
> NIST RBAC model (users get roles, roles carry permissions); the content is specific to
> SigKollect and comes from the brief (section 2), the lab 2 asset inventory and lab 2's R-09, R-10
> and R-11. Facts the brief does not state are marked **Assumption** and need Lawal's answer.

**SigKollect is fictional.** This document is part of a lab.

## How to read this

- A **role** is a job function: what a person does, not who they are or which team they sit in.
  A person holds the base role plus one or more functional roles.
- **Access** lists each system by its inventory ID and the level the job needs:
  - `use`: sign in and work on one's own items (email, chat, own HR record);
  - `read`: see records that are not one's own;
  - `write`: create or change records;
  - `approve`: confirm a change someone else made (the second check);
  - `admin`: change the system's settings or other people's access.
- **Privileged** is yes when the role can change production, change other people's access, or move
  money. Privileged roles get stronger sign-in and more frequent review (milestone 2).
- **Owner** approves who joins the role and answers for it in the access review. The owner is never
  the only member of a privileged role, so nobody approves their own access.
- Systems not in any role: I-03, the legacy server, is being switched off (lab 2, TR-04); I-06,
  staff devices, is managed by device policy, not by roles.

## Roles

| role_id | name | job_function | team | owner | access | privileged | notes |
|---|---|---|---|---|---|---|---|
| ROLE-BASE | All staff | Everyone employed by SigKollect | All | IT and Systems Lead | A-06 use; A-07 use; A-05 use (own record) | no | Given on the start date, removed on the leaving date. Every other role sits on top of this one |
| ROLE-OPS-AGENT | Support agent | Answers merchant and customer tickets | Customer Operations | Head of Customer Operations | A-04 write (tickets); A-04 read (customer records, bank details masked) | no | Masked bank details come from lab 2 TR-22. Cannot change bank details at all (TR-02) |
| ROLE-OPS-LEAD | Support team lead | Supervises agents, handles escalations, requests bank detail changes | Customer Operations | Head of Customer Operations | A-04 write; A-04 read (full bank details, each view logged); A-02 write (request a bank detail change) | yes | **Assumption:** about 4 team leads among the 34. Requests a change; cannot approve it (see conflicts) |
| ROLE-FIN-ANALYST | Finance analyst | Reconciles payouts and prepares reports | Finance | CFO | A-02 read (payouts, reports) | no | Read only: reporting needs no change rights |
| ROLE-FIN-PAYOUT-APPROVER | Payout approver | Approves bank detail changes and payout exceptions | Finance | CFO | A-02 approve (bank detail changes, payout exceptions) | yes | Lab 2 TR-02: Finance approval and a call-back on the number on file. **Assumption:** 2 people, so one can cover for the other |
| ROLE-ENG-DEV | Engineer | Writes and reviews code, tests in non-production | Engineering | Head of Engineering | I-05 write (assigned repositories, no direct push to main); I-02 write | no | No production access. Repository access comes from the team's group, not from other engineers (R-10) |
| ROLE-ENG-MAINTAINER | Repository maintainer | Merges reviewed changes to main for the repositories they own | Engineering | Head of Engineering | I-05 approve (merge to main after review by someone else) | yes | A merge to main deploys to production through GitHub Actions (R-12), so this changes production |
| ROLE-ENG-PLATFORM | Platform engineer | Runs and repairs production infrastructure, on call | Engineering | CTO | I-01 admin; I-04 admin; I-02 admin | yes | **Assumption:** at most 4 people. Milestone 2 moves this to separate admin accounts with approval to elevate |
| ROLE-DATA-ANALYST | Data analyst | Builds reports and dashboards | Data and Analytics | Data and Analytics Lead | I-04 read (masked analytics copy only) | no | Lab 2 R-10: the data team works on a masked copy, never production |
| ROLE-IT-ADMIN | IT administrator | Creates and removes accounts, runs Workspace, Slack and Keycloak | IT and Systems | CTO | A-06 admin; A-07 admin; identity provider (Keycloak) admin | yes | Owner is the CTO, not the IT lead, so IT does not approve its own access. Acts on HR's record, never on a Slack request (R-09) |
| ROLE-HR-ADMIN | People administrator | Records joiners, movers and leavers | People | Head of People | A-05 write (all staff records) | yes | The HR record drives every account change, so this role decides who has access. See conflicts |
| ROLE-COMPLIANCE | Compliance officer | Investigates complaints, checks AML, samples full-detail views | Compliance | Head of Compliance | A-04 read (including the log of full-detail views); A-02 read | no | Samples the logged views from TR-22, which is how R-11 is caught |
| ROLE-PRODUCT | Product manager | Plans features and checks them before release | Product | Head of Product | I-02 read; A-02 read (non-production) | no | No production data |
| ROLE-SALES | Sales and partnerships | Onboards merchants and partners, answers questionnaires | Sales and Partnerships | Head of Sales and Partnerships | A-03 read (partner settings) | no | Creating partner API keys stays with Engineering. **Assumption:** sales never needs to issue keys |
| ROLE-SECURITY | Security analyst | Investigates incidents, reviews access, reads logs | Security (vacant until appointed) | CEO | D-07 read (central logs, TR-11); A-04 read; I-01 read; identity provider read | yes | Read only, but it reads everything, so it is privileged. Held by the security lead once appointed |

15 roles. Executives hold ROLE-BASE plus the role of the team they run when their work needs it;
being an executive does not grant access by itself.

## Combinations to avoid (for milestone 2)

These pairs let one person do something that is meant to need two. Milestone 2 turns them into the
conflict matrix and a script that finds anyone who holds both.

| Pair | Why |
|---|---|
| ROLE-OPS-LEAD and ROLE-FIN-PAYOUT-APPROVER | One person could request a bank detail change and approve it: the R-13 fraud with no second check |
| ROLE-IT-ADMIN and ROLE-HR-ADMIN | One person could record a fake joiner and create their account, or skip a leaver |
| ROLE-ENG-DEV and ROLE-ENG-MAINTAINER on the same change | Allowed as roles, but GitHub branch protection must stop anyone approving their own pull request |
| ROLE-IT-ADMIN and ROLE-SECURITY | The person who grants access would also review it |

## Assumptions, answered (D-92)

Lawal accepted the draft's four assumptions as recommended on 2026-12-02.

1. Customer Operations has about 4 team leads. Agents escalate to their lead, not to the Head of
   Customer Operations.
2. At most 4 platform engineers hold production admin. The CTO does not: being an executive does
   not grant access, and the CTO already owns ROLE-ENG-PLATFORM and ROLE-IT-ADMIN, so the CTO
   would approve their own access.
3. Sales does not issue partner API keys. Engineering creates them; Sales only reads partner
   settings.
4. No role is missing. The board's investor director has no system access.
