# SigKollect ALE: R-13 and R-15

> Filled by the agent at Lawal's request (D-81), with every assumption numbered below. Lawal accepted
> the assumptions as written on 2026-11-30 (D-82). The sums are worked by hand: change an assumption,
> then update the calculation tables and the Result rows before the build. Plan, lab 2 step 7:
> every input is sourced or marked as an assumption.

**SigKollect is fictional.** This document is part of a lab. All amounts are US dollars, rounded.

## The method

- **SLE** (single loss expectancy): the loss from one event. Here it is built from its parts.
- **ARO** (annualised rate of occurrence): how many times the event happens in a year. It can be
  above 1 or a fraction (once in ten years is 0.1).
- **ALE = SLE × ARO.** Worked out twice: inherent (today) and residual (after treatment).
- **Is the control worth it?** The ALE drop (inherent ALE − residual ALE) against the control's yearly
  cost.

The 5 × 5 likelihood bands give the ARO range for an event that happens at most once a year: 1 under
0.05, 2 from 0.05 to under 0.2, 3 from 0.2 to under 0.5, 4 from 0.5 to 0.8, 5 above 0.8. Each ARO below sits
inside the band of the risk's likelihood score, so the ALE and the register agree.

## Facts used (sourced)

| Fact | Value | Source |
|---|---|---|
| Annual revenue | About $6 million (2026) | Brief §1 |
| Payments processed | About $500 million a year | Brief §1 |
| Fees | About 1.2% of money processed | Brief §1 |
| Merchants on one payout report | Fewer than 1,000 | D-74 |
| Financial loss tolerance | $50,000 per event, $100,000 a year | Risk appetite row 4 |
| R-13 likelihood | Inherent 3, residual 1 | Register (D-75, D-79) |
| R-15 likelihood | Inherent 2, residual 2 | Register (D-75, D-79) |
| NDPA penalty ceiling for a data controller of major importance | The greater of ₦10,000,000 and 2% of annual gross revenue in the preceding financial year | NDPA 2023 s.48(2), as quoted by the NDPC (ndpc.gov.ng/faqs, read 2026-11-30). The Act's own text was not re-read for this figure |
| SigKollect's NDPA tier | Major importance, Ultra-High Level | Doc 9, R-1 |

## Assumptions

| ID | Assumption | Why this value |
|---|---|---|
| A-1 | 800 merchants receive payouts | The brief gives fewer than 1,000 per payout report (D-74). 800 leaves room for inactive ones |
| A-2 | Payouts run once a day, on about 250 working days a year | Next-day settlement is common for card gateways. Not checked for Nigeria; weekly payouts would make one redirected payout about five times larger |
| A-3 | The attacker picks a large merchant: $5 million a year, 1% of all volume | An attacker inside the support tool can see merchants and picks one worth the effort. The average merchant (A-1) processes about $625,000 a year |
| A-4 | One daily payout to that merchant: $5,000,000 ÷ 250 = $20,000 | From A-2 and A-3 |
| A-5 | Today, 3 payouts go out before anyone notices | No notice to the merchant and no second check, so the merchant finds out when money stops arriving and reports it a day or two later |
| A-6 | After TR-02, at most 1 payout goes out | The merchant gets a notice of the change at once (TR-02), and Finance must approve the change first |
| A-7 | 20% of redirected money is recovered | Money sent to an attacker's account is usually moved on within hours. A rough figure, not sourced |
| A-8 | SigKollect refunds the merchant in full | The payout went to the wrong account because of SigKollect's own control failure. A merchant would not accept the loss |
| A-9 | Investigation, staff time and goodwill credit: $10,000 per event | About two weeks of staff and management time plus a fee credit to the merchant |
| A-10 | Chance the merchant leaves: 50% today, 25% after TR-02 | The register's impact reason: a merchant whose payout goes to an attacker is likely to leave. After TR-02, at most one payout is lost and the merchant got an early notice |
| A-11 | A leaving merchant costs one year of fees: $5,000,000 × 1.2% = $60,000 | Brief §1 fee rate |
| A-12 | ARO for R-13: 0.3 today, 0.03 after treatment | Inside the bands for likelihood 3 (0.2 to 0.5) and 1 (under 0.05) |
| A-13 | TR-01 yearly cost: $1,500 | Two security keys for each of 34 agents at about $50 each (about $3,400, price not checked), spread over three years, plus some admin time. Google Workspace is already paid for |
| A-14 | TR-02 yearly cost: $2,000 | About 300 bank-detail changes a year, 20 minutes each for the Finance approval and call-back (100 hours at about $15 an hour), plus the merchant notice built once |
| A-15 | R-15 scenario: the identity-verification provider is breached, exposing BVN and NIN of 20,000 people | It holds restricted data for every person SigKollect verifies. 20,000 is an assumption for merchants and small-business owners. A card processor breach is the processor's own PCI DSS duty first |
| A-16 | Notification and support: $2 per person = $40,000 | Email notices, a support surge and staff time. Credit monitoring offers are rare in Nigeria (not checked), so none is costed |
| A-17 | Investigation and legal: $40,000 | Outside lawyers, a review of the supplier's incident report, and the regulator correspondence |
| A-18 | Penalty: a 50% chance of half the ceiling today ($30,000 expected); a 20% chance after TR-17 ($12,000 expected) | Ceiling: 2% of about $6 million is $120,000, far above ₦10 million at any 2026 rate. A ceiling is not the expected fine, so half is used. A controller that assessed its supplier and has the contract terms (TR-17) can show due care, so the chance falls |
| A-19 | 2% of merchants leave after a public breach: 2% × $6 million = $120,000 of fees | A breach at SigKollect's supplier still reaches the press as a SigKollect breach |
| A-20 | ARO for R-15: 0.1, inherent and residual | Inside the band for likelihood 2 (0.05 to 0.2). TR-17 and TR-23 cannot stop the supplier being breached (D-79), so the ARO does not move |
| A-21 | Cyber insurance: $15,000 a year premium, $10,000 deductible, $500,000 limit | No sourced price for a Nigerian fintech of this size. Change it when a broker quote exists |
| A-22 | The policy pays notification, investigation and legal costs. It does not pay the penalty or the lost fees | Whether Nigerian regulatory penalties are insurable is not checked. Lost customers (reputation) are rarely covered. So the insurer pays $80,000 − $10,000 deductible = $70,000 |
| A-23 | TR-17 yearly cost: $5,000 | Staff time to collect supplier reports and check contracts each year |

## R-13: payouts redirected through a compromised account

Scenario: an attacker who phishes a support agent changes a merchant's bank details, and payouts go
to the attacker's account.

| Input | Inherent | Residual (TR-01, TR-02 done) | Assumption |
|---|---|---|---|
| One payout to the target merchant | $20,000 | $20,000 | A-3, A-4 |
| Payouts redirected before anyone notices | 3 | 1 | A-5, A-6 |
| Money redirected | $60,000 | $20,000 | |
| Less money recovered (20%) | −$12,000 | −$4,000 | A-7 |
| Refund to the merchant, net | $48,000 | $16,000 | A-8 |
| Investigation, staff time, goodwill credit | $10,000 | $10,000 | A-9 |
| Expected lost fees if the merchant leaves | $30,000 (50% × $60,000) | $15,000 (25% × $60,000) | A-10, A-11 |
| **SLE** | **$88,000** | **$41,000** | |
| **ARO** | **0.3** | **0.03** | A-12 |
| **ALE** | **$26,400** | **$1,230** | |
| Yearly cost of TR-01 and TR-02 | | $3,500 | A-13, A-14 |

- **ALE drop: $25,170 a year, for $3,500 a year.** The controls pay for themselves about seven times
  over. TR-01 also treats R-07 and R-09, so this understates its value.
- **The inherent SLE ($88,000) is above the $50,000 event tolerance**, as the register's impact reason
  said. The residual SLE ($41,000) is under it.

## R-15: a supplier breach exposes SigKollect data

Scenario: the identity-verification provider is breached, and BVN and NIN of the people SigKollect
verified are exposed. SigKollect still notifies the NDPC and the people affected.

| Input | Inherent | Residual (TR-17, TR-23 done) | Assumption |
|---|---|---|---|
| People affected | 20,000 | 20,000 | A-15 |
| Notification and support | $40,000 | $40,000 | A-16 |
| Investigation and legal | $40,000 | $40,000 | A-17 |
| Expected regulatory penalty | $30,000 | $12,000 | A-18 |
| Fees lost from merchants who leave | $120,000 | $120,000 | A-19 |
| **SLE** | **$230,000** | **$212,000** | |
| Paid by the insurer | n/a | −$70,000 | A-21, A-22 |
| **SLE that SigKollect bears** | **$230,000** | **$142,000** | |
| **ARO** | **0.1** | **0.1** | A-20 |
| **ALE that SigKollect bears** | **$23,000** | **$14,200** | |
| Yearly cost: premium and TR-17 | n/a | $20,000 ($15,000 + $5,000) | A-21, A-23 |

- **ALE drop: $8,800 a year, for $20,000 a year.** On R-15 alone, the treatment costs more than the
  loss it removes.
- **But the premium is not R-15's alone.** The same policy pays notification, investigation and legal
  costs for any breach: R-03, R-04, R-05, R-07 and R-12 too. Insurance has to be judged against all
  the risks it covers, not one.
- **The largest part of the loss is not insurable here.** $120,000 of the $230,000 is lost merchants.
  Only the merchants' trust protects that, which is why TR-17's evidence and a fast, honest notice
  matter more than the policy.
- **Even the residual SLE ($142,000) is above both financial tolerances** ($50,000 an event, $100,000
  a year). That agrees with D-80: R-15 stays above appetite and the board accepts it.

## Result

| Risk | ALE inherent | ALE residual | ALE drop | Yearly cost | Worth it on this risk alone? |
|---|---|---|---|---|---|
| R-13 | $26,400 | $1,230 | $25,170 | $3,500 | Yes, about seven times over |
| R-15 | $23,000 | $14,200 | $8,800 | $20,000 | No. The premium needs the other breach risks to justify it, so TR-23 now covers them (D-82) |

What the ALE shows that the 5 × 5 score does not: R-15's residual score is 10 and R-13's is 3, but
the money tells a sharper story. R-13's controls are cheap and remove almost all of its loss.
R-15's insurance only makes sense as cover for several risks at once, and half of R-15's loss is
lost trust that no policy pays for.

Changing an assumption does not update the sums: rework the calculation tables and the Result rows
by hand, then run the build. A-2 (payout frequency), A-15 (people affected)
and A-21 (the premium) move the results most.
