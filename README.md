# AgentMirror · Track 3

Open **submission/track3-rehearsal.html** in a browser for the offline, synthetic example. Download its rehearsal original and choose **Check original file**. An unchanged file matches, and an edited copy produces a mismatch. The team starts with an empty ledger.

## Team dashboard

From the extracted folder, using Python 3.12 or 3.13 and uv, run:

```sh
uv run --with streamlit==1.68.0 --with 'pydantic>=2' --with pyyaml streamlit run track3_dashboard.py --server.address=127.0.0.1
```

Under **Record evidence**, select your own saved HAR with response bodies. For a terminal capture, select a single-capture text receipt and its box. Review the proposed captures and confirm ownership to record them. Under **Submission**, download the single-file team HTML and copy the build description. Keep original evidence on your computer.

## Offline CLI

The command line uses only the Python standard library.

```sh
python3 track3.py inspect capture.har
python3 track3.py record capture.har --select 1 --team-owned
python3 track3.py export team-showcase.html
python3 track3.py check 1 capture.har
```

For a text receipt, include the correct box in both inspect and record, for example `--box C01`. Selecting several reviewed candidate numbers records multiple captures in one operation. Re-imports keep the original receipt. Use the dashboard to revise impact labels or exclude a capture from the count and showcase. Each export requires a new filename.

Browser recordings use exact in-scope hosts, saved response bodies and hashes. Text receipt attribution and capture impact come from the team. A matching SHA-256 digest checks file identity. Flag validity is decided by the organisers. The submission script and 55-second recording outline are in **submission/demo.md**.
