# host

The chat server: a small Node process that runs this Recipe on Pi and serves it over AG-UI on
`:8787`. Design: spec §2.

## What it does

- **Resolves the Recipe** once at start (`resolveRecipe` from `@introspection-ai/recipes`).
- **Identifies the caller** (spec §2): it asks the backend which user the thread belongs to. A
  new thread is unknown until the agent's `confirm_identity` links it.
- **Maps each thread to a session file**,
  `$SESSIONS_DIR/<channel>/<user>/<thread>.jsonl`, opened with Pi's file session manager through
  `createAgentSession({ sessionManager, clock, mcpBindings })`.
  - `clock` is the user's `time_zone` and `locale` (spec §3.5).
  - `mcpBindings` points `travel` at `$TRAVEL_MCP_URL` and `browser` at `$BROWSER_MCP_URL`, with
    the per-session headers `Authorization: Bearer $AGENT_SERVICE_TOKEN`, `X-Travel-Thread`, and
    `X-Travel-User`.
- **Says who the traveller is** at the start of every session: it calls the backend's
  `/internal/whoami` and adds one line to the system prompt (`transformSystemPrompt`). The line
  names the traveller, or says they're not known yet and to start with the `onboarding` skill
  (spec §3.4).
- **Serves AG-UI** with `createSessionAgUiAgent` + `serveAgUi`.
- **Records the traveller's words**: it posts each new user message to the backend's
  `/internal/utterances` before the turn runs.
- **Queues internal runs**: the backend resumes a conversation (`[approval …]`, `[disruption …]`,
  `[leg-cancelled …]`) by calling this host with `AGENT_SERVICE_TOKEN`. If the session is busy,
  the run waits until the current turn ends. The run's reply is returned to the backend's
  notifier.
- `GET /health`.

## Files (planned)

```
main.ts        HTTP server, routing, health
sessions.ts    thread → session file map; open, resume, queue
Dockerfile     Node 24, pnpm
try.mjs        a stock @ag-ui/client script: pnpm try <thread> "<text>"
```
