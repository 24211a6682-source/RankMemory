# RankMemory | Four-minute demonstration

## Before presenting

Open [readiness](https://rankmemory-api.onrender.com/health/ready) a few minutes early. Wait for ready. Sign in to [RankMemory](https://rankmemory-frontend.vercel.app) and check that Band is connected.
Use a fresh owner-controlled test workspace and register https://example.com for a clean run. Keep **Phase 12 Demo 18 Dec** available separately as the recorded fallback.
For a fresh run, use the workspace, website and audit IDs from the authenticated audit request path. Copy only the IDs. Never share request headers, cookies or a HAR.
Check the Band user session before presenting with list_audits. Renew through the [interactive login](phase-11-deployment.md) when expired.

## 0:00–0:45 | Show the evidence

“An SEO assistant can recommend the same tactic every week. What happens when it can recall a previous failure?”

Run a real audit. Open the missing description finding and point to the affected page, crawler provenance and evidence.
In the recorded run, one page scored 47 with five issues. Use the actual current numbers. Citation visibility was unavailable.

## 0:45–1:35 | Review the proposal

Choose **Without memory** and **Create action plan**. Show the Groq recommendation, before and after preview and change hash.
Explain that the recommendation comes from a validated choice and the draft comes from the page. The recorded draft ended mid-word. Flag that editorial defect.
Only a human reviewer may approve the exact isolated test change. If the action is advisory, the draft is unsuitable even for testing, or approval is withheld, switch to the recorded run.

## 1:35–2:20 | Execute and record

In Executions, the owner enters a truthful sandbox proof reference and selects **Authorize isolated test**. Return to the approved action and choose **Execute (isolated test)**.
Show the execution history. No request writes to example.com.

Choose **Record isolated test outcome**. Enter synthetic SEO scores 67 before and 60 after. Leave search positions blank. Use source `phase12-synthetic` and evidence “Scripted decline in an isolated experiment. No public website measurement.”
Say explicitly that neither number is the real crawl score. Choose **Save & queue for Hindsight**, then **Sync to Hindsight**. Check delivery is sent.

## 2:20–3:15 | Recall and change the decision

Show the returned synthetic facts and experiment reference. Two facts can describe one experiment.
On the same audit, choose **With Hindsight memory** and create another plan. Match the original issue and page.
The recorded response was “Pause this tactic and collect independent evidence.” Show the reference and advisory-only preview.
Explain that Hindsight supplied history and a local rule used the verified negative outcome. The two plans use different decision engines, so this is not a controlled model comparison.
Roll back the isolated execution while authorized, check history, then revoke authority.

## 3:15–4:00 | Ask Band

Use a fresh private RankMemory session. Substitute the three current IDs in this prompt.

> Use only RankMemory-MCP. For workspace_id W and website_id S, call recall_memory. Then call generate_recommendations for the same site with audit_id A and history none. Return statuses, synthetic fact count, experiment reference, model and action count only. Do not edit anything.

The verified chat returned two synthetic facts and five Groq actions. The second call demonstrates baseline inference. Show the dashboard for the changed decision.

## Fallback procedure

- If Render is waking, wait for readiness. Check saved history before retrying a timed-out mutation. Never blindly repeat an approval or execution.
- If Groq or Hindsight is unavailable, open the existing demo audit, plans and rolled-back history. Show the stored outcome and recorded Band reply. Label saved results as replay. A sent receipt alone does not prove recall.
- If Band cannot resume a thread, start a new private session. For an expired login renew locally. Never display credentials on a shared screen.
- If offline, show the [verification record](phase-12-verification.md) and [recorded comparison](phase-6-implementation-report.md). Direct history and Hindsight tied. Do not describe a replay as a live call.
