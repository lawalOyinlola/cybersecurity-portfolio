# SigKollect risk scoring scales

> Proposed by the agent (D-72). Lawal reviews the bands before scoring and changes any band that looks
> wrong. Every number here is an assumption for a fictional company, sized from the brief (about 150
> staff, about $6 million revenue a year) and the risk appetite. None is a sourced benchmark.

**SigKollect is fictional.** This document is part of a lab.

## How a risk is scored

1. Score **likelihood** from 1 to 5, using the table below, over the next 12 months.
2. Score **impact** from 1 to 5 on each of the five impact areas. The impact score is the
   **highest** of the five, not the average. One severe consequence is enough.
3. **Risk score = likelihood × impact**, from 1 to 25.
4. Write the reason for each score in one or two sentences. Point at the evidence: an event in the
   brief (E-1 to E-5), a gap in the gap analysis, or a published lab. A score with no reason is not
   finished.
5. Score each risk twice:
   - **Inherent:** as things are today, with only the controls that exist today.
   - **Residual:** after the treatment you propose. Leave it empty until lab 2's treatment step.

## Likelihood

| Score | Level | Meaning over the next 12 months | Evidence that points here |
|---|---|---|---|
| 1 | Rare | Less than 5% | No sign of it at SigKollect or at similar companies |
| 2 | Unlikely | 5% to under 20% | Seen at similar companies, not at SigKollect |
| 3 | Possible | 20% to under 50% | Attempts seen at SigKollect, or common at similar companies |
| 4 | Likely | 50% to 80% | It happened at SigKollect in the last two years and the cause is only partly fixed |
| 5 | Almost certain | More than 80% | It happened at SigKollect in 2026 and the cause is still open |

The brief dates every event (D-28) so that the last column can be applied: "has it happened here,
and when?" is part of every likelihood score.

## Impact

Score each area, then take the highest.

| Score | Financial loss (one event) | Customer and merchant data | Legal and regulatory | Availability of Checkout and the Partner API | Reputation and trust |
|---|---|---|---|---|---|
| 1 | Under $5,000 | No personal data involved | No breach of a rule | Under 15 minutes | No one outside SigKollect notices |
| 2 | $5,000 to $50,000 | Internal data only | A breach of an internal policy | 15 to 30 minutes | One merchant complains |
| 3 | $50,000 to $250,000 | Confidential data of fewer than 100 people | A regulator asks questions | 30 minutes to 4 hours | Several merchants complain, or a key merchant's security review fails |
| 4 | $250,000 to $1 million | Restricted data (identity, bank, card) of fewer than 1,000 people, or any breach that must be reported | A reportable breach, or a notification sent late | 4 to 24 hours | A merchant leaves, or local press covers it |
| 5 | Over $1 million | Restricted data of 1,000 people or more | Enforcement: a fine, an order, or a licence condition | Over 24 hours | National press, or several large merchants leave |

Where the bands come from:

- **Financial:** the risk appetite allows $50,000 for one event (row 4). Band 2 ends there, so a
  financial impact of 3 or more is outside the appetite on its own. $1 million is about a sixth of
  revenue.
- **Customer data:** the data classes come from the AI use policy (section 3). Any reportable
  breach is at least a 4, because it starts the notification clocks (governance cadence, part 3).
- **Availability:** the risk appetite allows 30 minutes of unplanned downtime a month (row 3). Band
  2 ends there.
- **Legal and reputation:** these follow risk appetite rows 2 and 7.

## Risk levels and the appetite

| Score | Level | What happens |
|---|---|---|
| 1 to 4 | Low | Within every appetite |
| 5 to 9 | Medium | Within the appetite for cautious and open categories only |
| 10 to 14 | High | Treated, unless the category is open and the reward is clear |
| 15 to 25 | Critical | Always treated, or taken to the board |

A risk is **within the appetite** when its score is not above the threshold for its category
(risk appetite, "Treat if score above"): customer data 4, legal 4, availability 6, financial loss 6,
suppliers 6, technology change 12, reputation 6. When a risk fits two categories, the lower
threshold applies. Above the threshold, the risk is treated, or the board accepts it (RACI row 5).

The build step works out the score, the level and the appetite check from the CSV, so you only
enter the likelihood, the impact and the reasons.
