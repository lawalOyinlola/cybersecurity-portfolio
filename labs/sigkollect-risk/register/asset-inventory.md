# SigKollect asset inventory

> Seeded by the agent from the company brief (D-72). Lawal checks each row and its owner. Facts the
> brief did not state were settled on 2026-11-27 (D-73).

**SigKollect is fictional.** This document is part of a lab.

Every risk in the register names the assets it affects by ID. An asset with no risk against it is
fine. A risk with no asset is not.

Owners come from the brief's leadership table and the charter (section 5): one named owner for each
asset (charter principle 2). Data classes come from the AI use policy (section 3).

## Data

| ID | Asset | Class | Owner | Notes | Source |
|---|---|---|---|---|---|
| D-01 | Card payment data | Restricted | CTO | Passes through to the card processor, so most card data does not enter SigKollect's systems | Brief §1, data held |
| D-02 | Identity data (BVN, NIN) | Restricted | Head of Compliance | Collected for customer due diligence on small-business owners | Brief §1 |
| D-03 | Merchant and small-business bank details | Restricted | Head of Customer Operations | Used for payouts | Brief §1 |
| D-04 | Merchant payout reports | Restricted | CFO | Include merchants' bank details, fewer than 1,000 merchants per report (D-74). A copy sits on the forgotten reporting server | E-1 |
| D-05 | Customer records in the support tool | Confidential | Head of Customer Operations | Reachable with one support agent's password | E-4 |
| D-06 | Staff records | Confidential | Head of People | HR data, in the HR system | Brief §1 |
| D-07 | System and security logs | Restricted | IT and Systems Lead | Kept on each server, 14 days only | E-3, E-5 |
| D-08 | Source code and secrets | Confidential (secrets: Restricted) | Head of Engineering | In GitHub | Brief §1, technology |

## Applications

| ID | Asset | Owner | Notes | Source |
|---|---|---|---|---|
| A-01 | SigKollect Checkout (gateway and payment links) | CTO | Next.js front end. The payment-link page was probed with SQL injection strings | Brief §1, E-3 |
| A-02 | SigKollect Business (account app) | Head of Product | Transfers and payouts for small businesses | Brief §1 |
| A-03 | Partner API and webhooks | CTO | Partners start payments and receive webhooks | Brief §1 |
| A-04 | Support tool | Head of Customer Operations | No MFA. Used by 34 Customer Operations staff | E-4, brief §2 |
| A-05 | HR system | Head of People | Records joiners and leavers | Brief §2 |
| A-06 | Google Workspace | IT and Systems Lead | Email and documents | Brief §1, third parties |
| A-07 | Slack | IT and Systems Lead | Internal chat. Access is requested here | Brief §2 |

## Infrastructure

| ID | Asset | Owner | Notes | Source |
|---|---|---|---|---|
| I-01 | Azure production environment | CTO | Hosts Checkout, Business and the Partner API | Brief §1 |
| I-02 | Azure non-production environments | Head of Engineering | Staging and test environments. Whether they hold copies of production data is not yet known | Charter §2 scope (production and non-production); D-73 |
| I-03 | Legacy reporting server | IT and Systems Lead | Unsupported operating system, reachable from the internal network, left after the Azure move. Still running: nobody owns it, so nobody has approved turning it off (D-74) | E-1 |
| I-04 | PostgreSQL databases | CTO | Production data | Brief §1, technology |
| I-05 | GitHub and GitHub Actions | Head of Engineering | Code, CI and deployment. Engineers grant each other repository access | Brief §1, §2 |
| I-06 | Staff devices | IT and Systems Lead | Lagos office and remote staff | Charter §2 scope |

## People and teams

| ID | Group | Size | Owner | Why it is an asset at risk | Source |
|---|---|---|---|---|---|
| P-01 | Customer Operations agents | 34 | Head of Customer Operations | The largest team with access to customer records. E-4 started here | Brief §2, E-4 |
| P-02 | Engineers | 52 | Head of Engineering | Grant each other repository access and deploy to production | Brief §2 |
| P-03 | IT and Systems | 3 | IT and Systems Lead | Create every account, on request in Slack | Brief §2 |
| P-04 | Data and Analytics | 7 | CTO | Read access to production data | Brief §2 |

## Processes

| ID | Process | Owner | State today | Source |
|---|---|---|---|---|
| PR-01 | Joiners, movers and leavers | Head of People | HR records leavers; IT is not always told | Brief §2, gap analysis row 11 |
| PR-02 | Change and deployment | Head of Engineering | No security step in the pipeline | E-2, gap analysis |
| PR-03 | Patching | CTO | No target; a critical fix took five weeks | E-2 |
| PR-04 | Incident response | Security lead (until appointed: the CEO) | No plan; E-4 was handled ad hoc | Gap analysis row 13 |
| PR-05 | Supplier onboarding | Business owner of each supplier | Suppliers not assessed | Gap analysis row 15 |
| PR-06 | Customer security questionnaires | Security lead (answers), Head of Sales (sends) | The EU merchant's questionnaire could not be answered | E-5, RACI row 19 |

## Third parties

| ID | Supplier | Handles | Owner | Source |
|---|---|---|---|---|
| T-01 | Card processor (fictional, unnamed) | Card payment data | CTO | Brief §1 |
| T-02 | Identity-verification provider (fictional, unnamed) | BVN and NIN | Head of Compliance | Brief §1 |
| T-03 | Microsoft Azure | All production systems | CTO | Brief §1 |
| T-04 | GitHub | Code, CI and deployment | Head of Engineering | Brief §1 |
| T-05 | Google Workspace | Email and documents | IT and Systems Lead | Brief §1 |
| T-06 | Slack | Internal chat and access requests | IT and Systems Lead | Brief §1 |
