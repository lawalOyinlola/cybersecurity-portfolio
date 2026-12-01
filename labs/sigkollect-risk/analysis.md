# Risk register for a fictional payments company: SigKollect

The second lab in the SigKollect programme turns the evidence from lab 1 into a scored risk register
for a fictional Lagos payments company: 37 assets, 18 risks scored on a 5 × 5 grid with a written
reason for every score, a treatment plan of 24 actions, annualised loss expectancy for two risks,
heat maps before and after treatment, and a three-page board paper that asks for three decisions.
Every output is built by one script from the two CSV files and the ALE worksheet's result table, so
no figure is typed twice.

## ⏱️ Two-minute view

- **The situation.** [Lab 1](../sigkollect-governance/analysis.md) gave SigKollect a governance
  pack: a risk appetite with a threshold for each category, and a list of control gaps sent on to a
  risk register. Lab 2 is that register.
- **What I built.** An asset inventory, 18 risk scenarios scored before and after treatment, a
  treatment plan mapped to CIS Controls v8.1 and NIST CSF 2.0, an ALE worksheet, a threat catalogue
  and a vulnerability list, two heat maps and a board risk paper.
- **The key findings.**
  - Before treatment, no risk was within the appetite. After it, 7 of 18 are, and 11 go to the
    board to accept.
  - For a customer data or legal risk with impact 5, the score cannot fall below 5, while the
    threshold is 4. Prevention alone can never bring those risks within the appetite.
  - The cyber insurance failed its own cost test on the risk it was bought for, and is kept because
    it covers six breach risks together.
  - Grouping threats by source showed the register had no availability risk at all. An eighteenth
    risk, a database restore that has never been tested, came out of that.
- **The deliverable.** The [board risk paper (PDF)](./dist/sigkollect-board-risk-paper-v1.0.pdf),
  the [register](./register/risk-register.csv) and
  [treatment plan](./register/treatment-plan.csv) as CSV, and the
  [build script](./tools/build-register.py) that makes everything else.

## 📖 Context

SigKollect is invented, and so is everyone in it. It collects payments through a checkout, a
small-business account and a partner API, runs on Azure with PostgreSQL, and holds card, identity
(BVN, NIN) and bank data for merchants in Nigeria and the EU. Its 2026 history has five events,
each backed by a lab I had already published:

| Event | What happened | Evidence lab |
|---|---|---|
| E-1 | A forgotten server on an unsupported OS, holding payout reports | [Pentest lab](../apple-silicon-pentest-lab/analysis.md) |
| E-2 | A critical framework fix took five weeks to reach production | [CI/CD pipeline](../cicd-security-pipeline/analysis.md) |
| E-3 | SQL injection probes against the payment-link page, logs kept 14 days | [WAF lab](../waf-runtime-defence/analysis.md) |
| E-4 | A support agent entered a password on a phishing page, no MFA | [Phishing bridge](../phishing-simulation-lab/analysis.md) |
| E-5 | Nobody could say how a brute-force attack would be detected | [Wazuh detection](../wazuh-virustotal-response/analysis.md) |

Because every event has a month, the likelihood scale can ask "has this happened here, and when?"
and get an answer. That is what makes the scores checkable.

## ⚙️ Action

I ran the lab as a set of logged decisions, as in lab 1. An AI assistant set out the options,
seeded the inventory and the scenarios, wrote the treatment plan, the ALE worksheet and the build
script at my request, and reviewed my scores. I made every decision. I scored the first risks by
hand and had the assistant review them; where its review rewrote my entries, the register's notes
column keeps my first scores. The assistant scored the rest, and I reviewed and accepted them.

1. **Scales.** Likelihood from 1 to 5 over 12 months, each band naming the evidence that points to
   it. Impact on five areas (money, customer data, legal, availability, reputation), scored as the
   highest of the five, not the average. The bands come from the lab 1 risk appetite: band 2 of the
   money scale ends at $50,000, the most one event may cost.
2. **Asset inventory.** 37 assets with IDs and one owner each: data, applications, infrastructure,
   people, processes and suppliers. Every risk names the assets it affects, and the build stops if
   an asset ID does not exist.
3. **Scenarios and inherent scores.** Each risk is one sentence of cause, event and consequence,
   tied to an event, a gap from lab 1 or a published lab. Each score has a reason that points at
   that evidence.
4. **Treatment plan.** 24 actions, each with risks, an owner, a due date, an effort level, CIS v8.1
   and CSF 2.0 references and a "done when" test. One action often treats several risks, so the
   actions live in their own CSV.
5. **Residual scores.** Each risk scored again as if its actions had passed their tests. Preventive
   controls lower likelihood; impact falls only when an action makes one event smaller.
6. **Above the appetite.** For each risk still above its threshold: more treatment, transfer of the
   money side, or acceptance by the board. Accepted risks are reviewed every month and re-accepted
   by the board after 12 months.
7. **ALE.** For a fraud risk (redirected payouts) and a supplier breach, with 23 numbered
   assumptions. Breach-cost averages are vendor-reported, so the supplier-breach loss is built from
   its parts instead.
8. **Threat catalogue and vulnerability list.** Generated from the register. Threat sources follow
   NIST SP 800-30 Rev 1, Appendix D, Table D-2.
9. **Heat maps and the board paper.** One Python script, standard library only, works out every
   score, level and appetite check, writes both heat maps and the two Markdown views, and prints the
   board paper to PDF through headless Chrome.

## ✅ Result

<p align="center">
  <a href="./dist/sigkollect-board-risk-paper-v1.0.pdf"><img src="./preview.png" alt="Page 1 of the SigKollect board risk paper, version 1.0, 1 December 2026: three decisions asked of the board (approve 24 actions, accept 11 residual risks above the appetite, buy cyber insurance), an empty decision record, and three figures: 18 risks in the register, 0 then 7 within the appetite, 11 for the board to accept." width="420"></a>
</p>

_Full deliverable: [SigKollect board risk paper v1.0 (PDF)](./dist/sigkollect-board-risk-paper-v1.0.pdf)_

| | Before treatment | After treatment |
|---|---|---|
| Within the appetite | 0 of 18 | 7 of 18 |
| Critical (15 to 25) | 8 | 0 |
| High (10 to 14) | 8 | 3 |
| Sum of all scores | 249 | 110 |

![Heat map before treatment: 18 risks on a 5 by 5 grid, none within the appetite, eight in the critical band.](./dist/heatmap-inherent.svg)

![Heat map after treatment: 7 risks within the appetite and 11 above it, none in the critical band.](./dist/heatmap-residual.svg)

On each map, a risk ID is filled when the risk is above its own category's threshold and outlined
when it is within. The appetite differs by category, so it cannot be one line on the grid.

**The impact-5 finding.** Customer data and legal risks have a threshold of 4. A risk whose worst
outcome is a breach of restricted data for 1,000 people or more has impact 5, so even at likelihood
1 it scores 5. No amount of prevention brings it within the appetite. It needs a control that makes
one event smaller (holding less data, masking, segmentation), insurance for the money, or the
board's signature. That is why the board is asked to accept 11 risks, and why the paper says so in
plain words rather than hiding it in a table.

**The ALE.**

| Risk | ALE before | ALE after | Drop | Yearly cost | Worth it on this risk alone? |
|---|---|---|---|---|---|
| Payouts redirected through a phished account | $26,400 | $1,230 | $25,170 | $3,500 | Yes, about seven times over |
| A supplier breach exposes customer data | $23,000 | $14,200 | $8,800 | $20,000 | No |

The second row is the useful one. The insurance premium is more than the loss it removes from the
risk it was bought for, so the policy was widened to cover every breach risk it would pay for, and
judged against all six together. Half of that risk's loss is merchants who leave, which no policy
pays.

**The baseline gap.** Lab 1 chose CIS Controls IG1 as the technical baseline. Half of the 24 actions
(12) need at least one safeguard from IG2 or IG3, because SigKollect's events sit where IG1 is thin:
application security, central logging and supplier management.

## 🔧 What I got wrong and fixed

- **My first scores for three risks shared one reason.** It said one scan would find a server that
  is only reachable from the internal network, and claimed "access to the entire system". A score's
  reason has to point at the evidence for that risk, not describe the attack in general.
- **My first residual scores lowered impact because a control now existed.** Dependency scanning and
  a WAF make a breach less likely; if one gets through, it reaches the same data. Three scores went
  from 2, 6 and 3 to 8, 10 and 10 in review.
- **A proposed fix, masking bank details, was first scored down to impact 2.** Records copied one by
  one are still a reportable breach, which is impact 4 on the scales. Logged and sampled full views
  lower the likelihood instead.
- **Every accepted risk first had the same review date,** 30 June 2027, the day five of them finish
  treatment. The review would have happened on the day of acceptance. It is now a rolling review.
- **The first threat catalogue grouped threats by their wording** and listed 17 threats for 17
  risks. Classifying each by source fixed it, and showed that every source was an attacker, a
  mistake or a rule: nothing for failing equipment, software or infrastructure. The eighteenth risk
  closes that gap.
- **A spreadsheet export changed every due date** in the treatment plan and moved one action's risks
  into the next row. The CSV was restored from git, which is the reason the CSV, not a spreadsheet,
  is the source.

## 🧠 What this demonstrates

A risk register where each score can be traced to a dated event, a gap or a lab, and where the
outputs cannot drift from the data because they are built from it. It shows the difference between
likelihood and impact controls in practice, quantitative risk analysis used to test a decision
rather than decorate one, and a board paper written as decisions with an empty record for the
board to sign, not as a status update. It also feeds the next lab: identity and access with
Keycloak, which treats the leaver, access-review and least-privilege risks here.

## ⚠️ Limits

- SigKollect, its people, its figures and its history are invented. Nothing here is client work.
- The scales, the ALE inputs and the premium are assumptions sized to the scenario, not sourced
  benchmarks, and each is written down as one.
- The NDPA penalty ceiling in the ALE comes from the NDPC's FAQ page; the Act's text was not
  re-read for that figure. Whether Nigerian regulatory fines are insurable is not checked.
- The residual scores are targets. Each becomes a fact only when its action's "done when" test
  passes, and none has been run.
- The register has 18 risks, not every risk SigKollect has. It covers the five events, the control
  gaps lab 1 sent on, the governance gaps that carry real risk, and one availability risk.

## 📂 Source materials

- [`dist/sigkollect-board-risk-paper-v1.0.pdf`](./dist/sigkollect-board-risk-paper-v1.0.pdf): the
  board paper.
- [`register/`](./register/): the sources. `risk-register.csv` and `treatment-plan.csv` are the
  source of truth; `scales.md`, `asset-inventory.md` and `ale.md` are their inputs.
- [`dist/`](./dist/): everything the script builds: both heat maps,
  [`threat-catalogue.md`](./dist/threat-catalogue.md) and
  [`vulnerability-list.md`](./dist/vulnerability-list.md).
- [`tools/build-register.py`](./tools/build-register.py): run `python3 tools/build-register.py`
  from this folder to rebuild `dist/`. It needs Python 3 and, for the PDF only, Google Chrome at
  `/Applications/Google Chrome.app/Contents/MacOS/Google Chrome`, or another Chrome or Chromium
  binary named in the `CHROME` environment variable (`CHROME=/usr/bin/chromium python3 ...`).
  Without one, it builds everything else and says it skipped the paper. It reads the ALE results
  from `register/ale.md`; it does not recalculate them, so rework those tables by hand after
  changing an assumption.
- [`CLAUDE.md`](./CLAUDE.md): the learning-mode rules I set for the AI assistant across this
  programme.

D-numbers in the files refer to the decision log in the private SigKollect workspace.
