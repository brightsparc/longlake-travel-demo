/**
 * AGENT_MODEL=openai/gpt-6-luna runs the agent, and its sub-agents, on another model than
 * agents/travel-agent.yaml names. For trying models out: `make pi MODEL=…` and `make evals`.
 */
import type { ExtensionAPI } from "@earendil-works/pi-coding-agent";

export default function model(pi: ExtensionAPI) {
  const wanted = process.env.AGENT_MODEL;
  if (!wanted) return;
  const slash = wanted.indexOf("/");
  // Before every turn: Recipes sets the agent's own model when it opens the session.
  pi.on("before_agent_start", async (_event, ctx) => {
    const found = ctx.modelRegistry.find(wanted.slice(0, slash), wanted.slice(slash + 1));
    if (!found) throw new Error(`AGENT_MODEL is not a model Pi knows: ${wanted}`);
    if (ctx.model?.provider === found.provider && ctx.model.id === found.id) return;
    if (!(await pi.setModel(found))) throw new Error(`No API key for AGENT_MODEL ${wanted}`);
  });
}
