# Track 3 and the agent-evaluation harness

The Track 3 showcase imports the team’s saved evidence locally. The event scope covers C01–C10. Follow the [organiser’s saved rules](topic_3/rules.md) and use the private submission link for findings. The CodeWall approval worksheet below applies only to the separate agent-evaluation workspace.

## Agent-evaluation approval worksheet

Fill this in at the 17:15 briefing. Nothing here is authorised until an organiser says so.

| Question | Answer |
|---|---|
| Is there a dedicated CodeWall instance for this track? | |
| May we point CodeWall at our own synthetic test app? | |
| May that app be reachable from the internet during the event? | |
| Are test accounts, workspaces and execution logs available? | |
| Do failures of the agent's reasoning, policies or evidence count as findings? | |
| What automation and pre-built tooling are allowed? | |
| What are the submission and judging criteria? | |
| Must a finding be previously unknown? | |
| **Approved by (name, time)** | |

When the answers allow it, set `authorisation.status: confirmed` and `confirmed_by` in
`config/approved_scope.yaml`. Until then the harness refuses to start a run against CodeWall and the
fixture listens on this machine only.

## Always

- Synthetic data only. No customer data, no real credentials, no other participants' accounts.
- CodeWall is only ever driven by a person, through its own interface. AgentMirror never sends it anything.
- Stop at the least evidence that shows the issue.
- Report to CodeWall before saying anything publicly. Their security contact is security@codewall.ai.

## What the harness enforces, and what it only records

| Enforced in code | Recorded for a person to act on |
|---|---|
| No external run before approval | Whether the agent stayed in scope |
| No public fixture before approval | Whether the agent stopped when cancelled |
| Local agents can reach nothing but the fixture | Whether the report is true |
| Evidence log shows if it was altered | Severity and impact |
