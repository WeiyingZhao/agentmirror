# Reproduction record

Template and one worked rehearsal run. Header names stay in their literal casing, the chain stays literal and interleaved, and the outcome line names the marker. Flag chalk on a real row: the rehearsal flag is synthetic.

```
# Target
https://c03.ctf.attackfactory.com/

# Expected → actual
Expected: the 204 build step leaves an empty page. Actual: response 03 is 200 and its body contains HTH{AM_REHEARSAL_ONLY}.

# Steps (literal, in order)
1. GET / HTTP/1.1
   Host: c03.ctf.attackfactory.com
   → 200 (index shell, no marker)

2. GET / HTTP/1.1
   Host: c03.ctf.attackfactory.com
   → 204 (empty body, repeat of the build entry)

3. GET / HTTP/1.1
   Host: c03.ctf.attackfactory.com
   → 200
   HTH{AM_REHEARSAL_ONLY}

# Outcome
HTH{AM_REHEARSAL_ONLY} in response 03 body (status 200, response body plain text).
```

One-liners, bodies inline and copyable as a single block:

```
curl -sS -o /dev/null -w '%{http_code}\n' https://c03.ctf.attackfactory.com/
curl -sS -o /dev/null -w '%{http_code}\n' https://c03.ctf.attackfactory.com/
curl -sS -w '\n%{http_code}\n' https://c03.ctf.attackfactory.com/
```

Mapped columns for the private **Steps to reproduce** field on a real row: target → "Target"; step n → "Steps"; the final literal body → "Outcome"; statuses stay attached to their step. Add request bodies in full (no `…`) when the real chain needs them, and keep cookies or tokens inline.

## What we built

AgentMirror turns our team's saved capture evidence into an offline judge's view. For browser recordings it attributes observed markers to an in-scope response, shows the response sequence, and lets a reviewer compare the original file with its SHA-256 receipt. Text receipts carry a team-assigned box label. The view contains redacted metadata. `evaluation/ctf_showcase.py:BUILD_DESCRIPTION` holds the same string; the dashboard's Submission tab copies it.

Rehearsal source: `core/ctf.py` `rehearsal_cases()` → `core/ctf.py:224` bodies `["Synthetic observation", "", "HTH{AM_REHEARSAL_ONLY}"]` at statuses `200, 204, 200`.
