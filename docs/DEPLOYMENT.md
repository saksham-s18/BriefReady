# Deployment

The `Dockerfile` at the repository root builds one container that serves the site and the API on one address. Any host that runs a Dockerfile works.

## Before you start

- Commit and push the code. Never commit `backend/.env`.
- Set these on the host, not in a file:

| Variable | Value |
|---|---|
| `BRIEFREADY_LLM_PROVIDER` | `gemini` |
| `GEMINI_API_KEY` | your key |
| `BRIEFREADY_LLM_BACKUP_PROVIDER` | `groq` (optional) |
| `GROQ_API_KEY` | your Groq key (optional) |

The image already sets production mode, the frontend folder and the proxy setting. The host supplies `PORT`.

## Render

1. In Render, choose **New > Blueprint** and select the repository. It reads `render.yaml`.
2. Paste the Gemini and Groq keys when asked.
3. Open the address Render gives you, then `/health`.

## Heroku

```bash
heroku create
heroku stack:set container
heroku config:set BRIEFREADY_LLM_PROVIDER=gemini GEMINI_API_KEY=your-key \
  BRIEFREADY_LLM_BACKUP_PROVIDER=groq GROQ_API_KEY=your-groq-key
git push heroku main
```

Heroku ends any request after 30 seconds. An analysis is limited to 24 seconds for this reason.

## Why not Vercel or GitHub Pages

Reviews are kept in the memory of one running process. Vercel runs the backend as functions that may start and stop between requests, so a review could disappear between two clicks. It would first need a shared store such as Redis. GitHub Pages serves static files only and cannot run the backend.

## Limits to know about

- **Run one instance with one worker.** Reviews are not shared between processes.
- **A restart or a new deployment deletes every open review.** The visitor's message stays in their browser tab, so they can check it again. Do not deploy during judging.
- **Free plans may put the app to sleep.** The first visit then takes up to a minute. Open the site shortly before a demo, or use a plan that does not sleep.
- **When Gemini fails or its quota runs out**, Groq answers and the page names it. If Groq fails too, the offline extractor answers and the page says so.
- `BRIEFREADY_TRUSTED_PROXIES=*` takes the last address in `X-Forwarded-For` as the visitor. If a host adds several proxies, visitors may share one rate limit of 20 analyses per minute. Raise `BRIEFREADY_RATE_LIMIT_PER_MINUTE` if judges see "Too many messages".
