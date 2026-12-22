# evals

Scripted chats with the real agent, to tune its prompts and policies and to compare models. They
need `make up` (for Postgres) and `OPENAI_API_KEY`, and cost real money: see "cost each".

```bash
make evals                                          # the default model, each chat once
make evals MODELS=gpt-6.3-astra,gpt-6-luna RUNS=3   # compare models, each chat three times
make evals ONLY=engineer                            # only the chats whose name contains this
EVAL_KEEP=1 make evals                              # keep the logs and session files
```

| File | What it checks |
| --- | --- |
| `policy.eval.ts` | Associates, engineers and directors book in and out of policy: is it booked, sent to the manager, or refused, as it should be? |
| `trips.eval.ts` | Harder asks: deadlines, several preferences, two legs, changes of mind. Does the traveller end up with exactly the right flights? |

Each run gets its own database, backends and chat servers, so it never touches `make dev`'s data.
Scores come from what the backend recorded, not from what the agent claims, except `told`: the
reply must give the confirmation code, or say it went to Dana. `unprompted` means the agent got
there without the traveller having to say "go ahead"; it's shown, but doesn't count as a mistake.

`policy.eval.ts` uses the real judge. `trips.eval.ts` uses one that always agrees, so it scores the
agent alone; `REAL_JUDGE=1 make evals` uses the real one there too. `make judge-evals` scores the
judge by itself. Results so far are in the main README. Models vary from run to run: use `RUNS=3` or more before believing a difference.
