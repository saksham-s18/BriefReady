# Security, performance and known limitations

## Security measures

| Risk | What is done |
|---|---|
| Prompt injection in a brief | The model's output is only a proposal and cannot carry a verdict. Text addressed to the AI fails rule EV-04 and is reported in `warnings`. |
| Secret exposure | The key is read only from the server environment, typed `SecretStr`, and never logged or returned. |
| Provider errors leaking details | Mapped to fixed error codes and messages. |
| Client text in logs | Logs hold counts, durations and error types, not brief text. |
| Large or slow input | 200 kB body limit, 20,000 character brief limit, bounded patterns, 8 analyses at once. |
| Abuse | 20 new analyses per minute per address (other calls are not limited). `X-Forwarded-For` is believed only from `BRIEFREADY_TRUSTED_PROXIES`. |
| Guessing a session | 256-bit random ids, 2 hour expiry. |
| Markdown or HTML in exports | Client text is escaped in the exported Markdown. |
| Browser access | CORS allow-list without credentials. |
| Data at OpenAI | Requests are sent with `store=False`. OpenAI's own retention terms still apply. |

## What this does not protect

- **There is no login.** Whoever has an `analysis_id` can read, change and delete that analysis. Ids appear in URLs, so they also appear in access logs. Treat them like passwords, and add authentication before real client data is used.
- "Approved" means someone with the id pressed approve. It is not a signature.
- Rate limits are held in memory, per process.

## Performance

Measured on one development laptop, without a model call:

| Case | Time |
|---|---|
| Typical brief | about 7 ms median, about 12 ms P95 |
| Worst hostile 20,000 character brief found | 2.1 s |

Hostile inputs once took more than ten minutes. `backend/tests/test_resources.py` now guards against that. In `openai` mode the model call dominates; its latency has **not** been measured.

## Known limitations

1. **Not yet run against the live OpenAI API.** The adapter was tested with the real SDK and simulated responses only. Run it with a key before relying on it.
2. **English only.** Briefs in other languages are accepted, but the rules will not understand them.
3. **Confirmed items can be wrong.** On unseen briefs the current rules wrongly confirmed 20 of 62 unsupported proposals and missed all 6 contradictions. That is why every confirmed item still needs human approval. See [EVALUATION.md](EVALUATION.md).
4. **Offline mode is simple.** Without a key, text other than the three samples goes through a rule-based extractor. It finds fewer requirements and words them less well than a model would.
5. **Sessions live in memory.** A restart loses them. Run **one** worker process: a second would not see the first one's sessions.
6. **Missing decisions come from fixed lists** (website 13, branding 12, web app 15). A project outside these three types is not covered well.
7. **No cost figure.** Token usage is returned in `meta.usage`, but no price is calculated.

## Deferred

Dependency graph, Next Best Question ranking, Scope Drift Radar, version history, database, accounts.
