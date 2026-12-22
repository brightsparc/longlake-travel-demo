# Architecture

What runs, how the parts talk to each other, and how to start them. For the reasons behind
the design, see [`spec.md`](spec.md). For the APIs, see [`travel-mcp.md`](travel-mcp.md).

## The system

Solid arrows work today. Dotted arrows are designed but not built.

```mermaid
flowchart TB
  T["Traveller"]
  M["Manager"]
  PIT["Pi terminal<br/>make pi, outside Docker"]

  subgraph compose["Your machine: Docker Compose, plus the backend"]
    AG["agent :8787<br/>Pi + Recipe"]
    CON["console :3000<br/>Next.js manager app"]

    subgraph backend["backend :8000"]
      MCP["MCP servers<br/>travel, mock browser"]
      API["Console API"]
      GATE["Policy gate<br/>Cedar + judge"]
      AIR["Mock airline"]
    end

    PG[("postgres :5432")]
    MP["mailpit :8025"]
  end

  T --> PIT
  T -->|AG-UI| AG
  M --> CON
  PIT -->|MCP| MCP
  AG -->|MCP| MCP
  CON -->|"approve, confirm level"| API
  API -.->|"resume the chat"| AG
  MCP -->|"quote, book"| GATE
  MCP -->|search| AIR
  GATE --> AIR
  backend --> PG
  backend -->|"sign-in codes"| MP
```

| Part | What it does | Code |
| --- | --- | --- |
| `agent` | Runs the Recipe on Pi, one session per chat, with an OpenAI model. Has no database access and can't book by itself. Asks the backend's `/internal` API who the traveller is, and records what was said there | `recipes/travelagent` |
| `backend` | Everything with consequences: identity, trips, policy, bookings | `app/travelagent` |
| Policy gate | Answers booked, awaiting approval or denied. The rules are the Recipe's Cedar files. The judge, a second OpenAI model, checks the traveller asked for the flight | `app/travelagent/gate`, `recipes/travelagent/policies` |
| Mock airline and browser | The same invented flights, for booking and for comparing fares | `app/travelagent/airline`, `browserbase` |
| `console` | The managers' web app: approvals, bookings and users. Cancelling a leg and the flights page aren't built yet | `console` |
| `postgres` | All data except chat transcripts | `db/migrations`, `db/queries` |
| `mailpit` | Shows every email the system sends. Nothing leaves your machine | |
| `pgadmin` | Browse the tables, at `:5050` | |

## Starting it

`make setup` fills in `.env` and generates the tokens the services share. After that:

1. `make up` starts Postgres, Mailpit and pgAdmin in Docker, and waits until they're healthy.
2. `make dev` runs the backend on your machine and reloads it when the code changes. Leave it running.
3. In other shells, `make pi` to chat as a traveller and `make console` to approve as a manager.

```mermaid
flowchart LR
  subgraph up["1. make up: Docker"]
    PG["postgres"] -->|healthy| MIG["migrate<br/>dbmate up, then exits"]
    MIG -->|succeeded| PGA["pgadmin"]
    MP["mailpit"]
  end
  BE["2. make dev<br/>backend :8000"]
  PI["3. make pi<br/>chat"]
  CON["3. make console<br/>admin site :3000"]
  up --> BE
  BE --> PI
  BE --> CON
```

`backend`, `agent` (the chat server) and `console` are also Compose services, but optional. For
everything in Docker, for example for a demo, stop `make dev` and use `make up-all`. The next
`make up` removes those three again. To start just one, run `make admin` for the console or
`docker compose up -d --build agent`. In Docker, `agent` and `console` reach the backend at
`host.docker.internal:8000`, which is port 8000 on your machine, so they work with `make dev` too.

| Service | Image | After a change |
| --- | --- | --- |
| `backend` | None with `make dev`; `docker/backend.Dockerfile` with `make up-all` | Code reloads by itself. Restart `make dev` after changing `.env` or the Recipe's policies |
| `agent` | `recipes/travelagent/host/Dockerfile` (Node, pnpm) | `docker compose up -d --build agent`: the Recipe is copied into the image |
| `console` | `console/Dockerfile` (Next.js) | Code reloads by itself with `make console`. In Docker, `make admin` |
| `migrate` | `amacneil/dbmate` | `make migrate` applies new files in `db/migrations` |
| `postgres`, `mailpit`, `pgadmin` | Published images | |

- **Optional:** `docker compose --profile chromium up -d chromium` starts a real browser on `:9222`.
  Nothing uses it yet.
- **Ports** are open to this machine only. The local and Docker copies of the backend
  and console share a port, so only one of each can run at a time.
- **Data** is in the `postgres` volume, and chat transcripts are in `.data/sessions`. `make down` keeps
  both, and `make reset` deletes both.
