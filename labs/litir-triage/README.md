# Litir Triage: a phishing triage engine that treats every email as the attacker

The fourth lab in the SigKollect programme, and the third AppSec lab. Milestone 1 is a
deterministic engine that reads a raw `.eml` file and explains its verdict rule by rule, and a
read-only demo that shows the hostile HTML behind four layers, each one tested alone. The code
lives in its own repository, [lawalOyinlola/litir-triage](https://github.com/lawalOyinlola/litir-triage);
this folder is the case study. The demo is live at <https://litir.lawaloyinlola.com>, and the
walkthrough is on the site:
[The Email Is the Attacker](https://lawaloyinlola.com/security/labs/litir-triage).

## ⏱️ Two-minute view

- **The situation.** SigKollect, a fictional Lagos payments company, has staff who report
  suspicious email and nobody with a way to triage it. A reported email is hostile input from end
  to end: its headers, its links, its attachments and its HTML were all written by the attacker,
  including the parts aimed at the tool that reads it.
- **What I built.** A Python 3.13 engine with 22 YAML rules (each with emails that must fire it
  and emails that must not), SPF, DKIM, DMARC and ARC worked out by the engine itself, link and
  lookalike checks that read hosts the way a browser does, attachment checks on the bytes, and
  optional URLhaus and VirusTotal lookups. Every indicator in a verdict is defanged by type. Then
  a Next.js triage screen, exported as a static site with per-page CSP hashes and hosted on
  Vercel.
- **The key findings.**
  - Two of Sublime Security's six public test emails came back clean: a CEO-fraud request for W-2
    forms from a Gmail account in the CEO's name (score 0), and a Google Docs link from another
    Gmail account (score 20, under the line of 30). Both senders really were Gmail, so every
    authentication check passes. What is fake is the person, and no rule knows who works at the
    company.
  - Untuned and offline, the engine flagged 76 of 506 real phishing emails (15.0%) and 7 of 30
    legitimate ones (23.3%). The 7 are all from the 10 legitimate emails built to look like
    phishing to a rule; the 20 everyday ones were not flagged.
  - A CSP on the email frame did not stop a `<meta http-equiv="refresh">` from taking the frame to
    a login page. The page's own CSP did, because a `srcdoc` frame inherits it.
  - The security audit found the page CSP allowed `'unsafe-inline'` scripts, and the email frame
    inherited that. Each page now allows only the SHA-256 hashes of its own inline scripts.
  - Hosting found two routing bugs on the first day live. Both failed closed, and both are fixed.
- **The deliverable.** The [engine and rules](https://github.com/lawalOyinlola/litir-triage/tree/main/src/litir),
  the [demo](https://litir.lawaloyinlola.com), the
  [security audit](https://github.com/lawalOyinlola/litir-triage/blob/main/tasks/security-audit.md)
  (44 controls) and the
  [legal pass](https://github.com/lawalOyinlola/litir-triage/blob/main/tasks/legal-audit.md).

<p align="center"><img src="./images/cover.png" alt="The Litir Triage demo with the email Urgent: Need W2s open: a green CLEAN 0 stamp, the line No rule fired, so the score is 0 of 100, and four evidence boxes for sender, links, attachments and authentication, each reading No rule fired. Over its lower right corner, a terminal running uv run litir analyze corpus/ | tail -4: 554 emails analysed, 76 of 506 phishing emails flagged (detection rate 15.0%), 7 of 30 clean emails flagged (false-positive rate 23.3%), and 10 of 18 emails outside a tier flagged." width="720"></p>

## 📖 Context

SigKollect is invented, and so is everyone in it. [Lab 1](../sigkollect-governance/README.md) gave
it a governance pack, [lab 2](../sigkollect-risk/README.md) a risk register and
[lab 3](../sigkollect-iam/README.md) its identities. Lab 4 is the mailroom: the place a reported
email lands.

In a real company this job belongs to a secure email gateway and a SOC analyst with a sandbox.
Litir does not replace either. It is the part in between that a small team usually skips: a
second opinion that shows its reasoning, so the person reading the verdict can disagree with it.
That is why the verdict comes from fixed rules, not a model. Offline, the same email gets the same
answer every time.

Milestone 2 adds a local LLM assistant that explains each verdict, attacks it with prompt
injection through the emails themselves, and contains it by design. The rules keep the authority
to decide, so an email that takes over the assistant still cannot talk its way to "clean".

## ⚙️ Action

I ran the lab as a set of logged decisions, as in labs 1 to 3. An AI assistant set out the
options for each decision, wrote most of the code and explained each part that carries a security
idea. I made the decisions, read the first email headers by hand before any code read them, ran
the tests, and broke each safety layer on purpose to see a test fail.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./images/one-run-dark.svg">
  <img src="./images/one-run-light.svg" alt="Litir's pipeline as eight stages. 1, Parse: Python's email package on the bytes only, with limits of 25 MB, 10 levels and 200 parts, and a malformed part recorded as evidence. 2, Sender: SPF, DKIM, DMARC and ARC checked by Litir itself (live only), Reply-To or Return-Path on another domain, brand names and lookalikes (UTS #39). 3, Links: each host read the way a browser reads it, link text that names one domain while the link goes to another, shorteners and free hosts. 4, Attachments: the real type from the bytes, double extensions and RTLO names, macros and YARA-X rules, PDF text read in a child process killed at 5 seconds. 5, Threat intel (live only): URLhaus and VirusTotal, lookups only, cached for a day. 6, Rules: 22 rules in YAML, weights added and capped at 100, suspicious from 30 and phishing from 70. 7, Verdict: score, label, every rule and why, every indicator defanged. 8, The demo: 54 emails analysed at build, a static read-only site.">
</picture>

1. **Sender.** The `From:` line is text the sender types, so the engine checks it against what the
   sender cannot write. It works out SPF, DKIM, DMARC and ARC itself instead of trusting the
   `Authentication-Results` header, and takes the connecting IP from the first `Received` hop it
   does not run. Lookalike domains go through Unicode's confusables skeleton (UTS #39), repeated
   until the string stops changing and run in both letter cases, so `pаypal` with a Cyrillic `а`
   and `rn` for `m` both match.
2. **Links.** Python's `urlsplit` reads `https://evil[.]example\@paypal[.]com` as PayPal; a
   browser goes to `evil[.]example`. The engine reads hosts the browser's way (backslashes, user
   names, percent escapes, IDNA2008), then scores link text that names one domain over a link to
   another, plus shorteners and free hosts from Sublime's lists, pinned to a commit and checked by
   hash.
3. **Attachments.** The real type comes from the bytes, not the name. The engine flags double
   extensions and right-to-left override names, finds VBA and Excel 4 macros, runs YARA-X rules
   for HTML login pages, HTML smuggling and PDFs that run script, and lists a ZIP's contents
   without unpacking it. Nothing is opened, run or written to disk.
4. **The analyzer as a target.** The parser stops at 25 MB, 10 levels and 200 parts. Punycode
   decoding is quadratic (a 16,000-character label took 15 seconds), so overlong domains are not
   converted, and PDF text is read in a child process killed at 5 seconds. A check that gives up
   scores as "scan incomplete" (30 points), so a file built to make the scanner quit does not come
   out clean. The verdict model's `Defanged` type refuses a live link, so a verdict holding one
   cannot be built.
5. **Outbound requests.** RDAP, URLhaus and VirusTotal run only with `--live`, because a lookup of
   an attacker's domain can tell them someone is looking. RDAP servers come only from IANA's list,
   redirects are refused, and nothing is ever uploaded.
6. **The viewer.** Four layers, each tested alone against a body that has not been cleaned, after
   a control run with every layer off shows the script running and the tracking pixel loading.
7. **Supply chain and CI.** Every pull request runs pytest, Vitest, Playwright, Semgrep, Trivy and
   a Gitleaks secret scan, all required before a merge to `main`. Scanner downloads are pinned and
   checked by hash.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./images/layers-dark.svg">
  <img src="./images/layers-light.svg" alt="A table of four layers against four things a hostile email tries. Layer 1, nh3 at build, tested by pytest, removes a script or event handler, a remote image, a form posted by a script and a meta refresh. Layer 2, the empty sandbox, stops the script, the form and the refresh, but the remote tracking pixel loads. Layer 3, the frame's own CSP, stops the script, the image and the form, but the meta refresh goes through. Layer 4, the page's CSP, stops all four, because a srcdoc frame inherits that policy and its default-src 'none' covers frames too.">
</picture>

## ✅ Result

The whole corpus runs offline in about six seconds on a laptop:

```text
$ uv run litir analyze corpus/ | tail -4
Emails analysed: 554
Phishing tier: 506 emails, 76 flagged (detection rate 15.0%): 15 phishing, 61 suspicious
Clean tier: 30 emails, 7 flagged (false-positive rate 23.3%): 0 phishing, 7 suspicious
Not in a tier: 18 emails, 10 flagged (flagged 55.6%): 3 phishing, 7 suspicious
```

| Measure | Result |
| --- | --- |
| Real phishing flagged (500 from Phishing Pot, 6 from Sublime) | 76 of 506 (15.0%) |
| Legitimate email flagged (30 written for the lab) | 7 of 30 (23.3%), all hard cases |
| Most frequent rule hits on Phishing Pot | Return-Path on another domain 102, Reply-To 86, shortener 39, free hosting 31, link text mismatch 26 |
| Tests | 609 pytest, 382 Vitest, 19 Playwright tests |
| Demo, live | 119 addresses checked: every header present, each page's CSP equal to the hashes of the HTML served |

A 15% detection rate would be bad for a filter, and Litir is not one. Offline, the heaviest rules
cannot fire: a URLhaus listing or many VirusTotal detections score 70 each and a new domain 30,
and all three need `--live`. The common hits are the weak ones, a 10-point Return-Path or a
20-point Reply-To, alone under the 30-point line. I did not change a weight after seeing the
results: tuning against the same 30 legitimate emails would make the false-positive rate measure
nothing.

## 🔧 What I got wrong and fixed

- **The frame CSP was not enough.** A CSP limits what a page loads, not where its frame
  navigates, so the meta refresh in a test email went through layer 3. The page's CSP stops it,
  and a test now proves that layer alone.
- **The page CSP allowed inline scripts.** Next.js writes inline scripts that differ on every
  page, and a static export cannot add a nonce, so the first policy allowed `'unsafe-inline'`, and
  the email frame inherited it. A build script now hashes each page's inline scripts into that
  page's own CSP, and Playwright opens every page with no CSP violation.
- **Two tools gave wrong answers.** olevba treats a file it does not recognise as VBA source, so a
  plain text file came back as "has macros"; the engine now trusts it only for a real Office
  container. puremagic calls every ZIP a Word document, so the engine reads the ZIP's directory
  itself first.
- **Vercel routed requests differently from the local server.** A missing address got Vercel's
  own 404 page, whose inline script the 404 CSP blocked, and `/privacy/` got the page under the
  404 page's CSP. Both failed closed: the page broke and nothing opened up. A route after the
  filesystem check and an optional trailing slash in each page's pattern fixed them, checked live
  after the merge.

## 🧠 What this demonstrates

- Treating input as hostile all the way down: the parser, the time a check takes, the output
  type and the outbound requests, not only the HTML.
- Defence in depth that is measured: each viewer layer is switched on alone, with a control run
  that proves the attack works when every layer is off.
- Detection engineering with honest numbers: an untuned baseline reported as a baseline, with the
  misses named and the reason for each.
- Reading a parser the way its consumer does: the link checks follow the browser's URL parsing,
  not Python's.

## ⚠️ Limits

- SigKollect is invented. Nothing here is client work, and the rules are untuned on purpose.
- SPF, DKIM, DMARC and ARC are worked out and shown, but no rule scores them yet.
- No rule reads body text, so plain-text CEO fraud and urgent payment requests score low. The
  watchlist protects five brands, not people. The next rule I would build flags a display name
  that matches someone inside the company on an address outside it.
- Link wrappers other than Microsoft Safe Links (Proofpoint, Mimecast) are not unwrapped.
- The detection rate is measured offline only.
- The demo's page CSP keeps `style-src 'unsafe-inline'`: the score bar uses style attributes. Its
  risk is CSS injection only, and it is recorded in the audit.
- The demo is read only, with no uploads. Analysing your own mail happens on your machine.

## 📂 Source materials

The code, rules, corpus, tests and audits are in the
[litir-triage repository](https://github.com/lawalOyinlola/litir-triage). To run the engine on
Sublime's six emails (the clone and `uv sync` need the network; the analysis runs offline):

```bash
git clone https://github.com/lawalOyinlola/litir-triage
cd litir-triage
uv sync
uv run litir analyze corpus/public/sublime/
```

Six lines come back, one per email. The two at `clean 0` and `clean 20` are the misses above.
`--live` sends the email's domains, links and file hashes to outside services, so think before
adding it to a real email.

- [Lab walkthrough on the site](https://lawaloyinlola.com/security/labs/litir-triage)
- [Read-only demo](https://litir.lawaloyinlola.com)
- [Security audit, 44 controls](https://github.com/lawalOyinlola/litir-triage/blob/main/tasks/security-audit.md)
- [Legal pass](https://github.com/lawalOyinlola/litir-triage/blob/main/tasks/legal-audit.md)
