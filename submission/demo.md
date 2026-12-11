# Demo video script — 58 s, 2 s buffer under the 60 s cap

Record rehearsal for practice; for the entry, swap card 1 for the team's real card and tab B for the real box. Rules: keep flags, credentials and unrelated tabs outside frame. Two tabs: A = showcase, B = live capture. One card from **Capture source** (tab B), not a bare shell.

| s | Tab | Show | Say |
|---|---|---|---|
| 0–3 | B | Live request to the box, address bar visible | "One request, captured in the browser." |
| 3–9 | B | Hit: response `03`, status `200`, body with the flag masked | "Response 03 carried the marker after a `204` build step." |
| 9–14 | A | Card summary for C03 · Capture 01, flag **masked** | "AgentMirror shows the same three responses in order." |
| 14–21 | A | **Check original file**, chosen with the original | "The original matches the receipt." |
| 21–29 | A | Same widget, edited copy | "One byte changed gives a mismatch. The check is local." |
| 29–36 | A | Open the card, marker line `03 · GET · 200` | "Only one line reads flag observed." |
| 36–43 | B→A | Copyable **Steps to reproduce** block (three `curl` lines) | "The exact requests are here, ready to replay." |
| 43–49 | A | **Trust line:** "Receipt — no request line." Then say it | "Receipt, no request line. The card never shows the flag." |
| 49–56 | A | Confirmation: this is rehearsal, synthetic | "This is the fixed rehearsal; the team's row replaces it." |
| 56–58 | — | Cut | "Submitted privately by 21:30." |

Capture clip: raw request and hit from tab B. Keep the flag masked on screen and unmask only the confirmation that there is a marker — never the full literal.

## What we built

AgentMirror turns the team's saved capture evidence into an offline judge's view. It ties browser captures to in-scope responses, shows a redacted response sequence, and lets a reviewer compare an original file with its recorded SHA-256 receipt. Terminal captures use a team-assigned text receipt. The showcase distinguishes team evidence from rehearsal.

## Private form

- **Flags captured / Steps to reproduce:** from the team's private records, not from the card.
- **What we built:** the block above, the restricted showcase link, and the case-card screenshot.
- **Video:** the clip above, cut at or before 60 s (length cap is enforced by the form).
