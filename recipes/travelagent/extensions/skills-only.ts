/**
 * The agent has Pi's `read` tool only so it can open its skills: Pi lists a recipe's skills in
 * the prompt only for an agent that can read files. This keeps `read` to the recipe's skills
 * folder, so it can't open anything else (.env, the database, other people's sessions).
 * A skill is always read whole: a model that reads the first 40 lines misses the rest, and
 * Recipes' footer moves to a skill's step only on a whole read.
 */
import { resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";
import { isToolCallEventType, type ExtensionAPI } from "@earendil-works/pi-coding-agent";

const SKILLS = fileURLToPath(new URL("../skills/", import.meta.url));

export default function skillsOnly(pi: ExtensionAPI) {
  pi.on("tool_call", async (event, ctx) => {
    if (!isToolCallEventType("read", event)) return;
    const path = resolve(ctx.cwd, event.input.path);
    if (path.startsWith(SKILLS.endsWith(sep) ? SKILLS : SKILLS + sep)) {
      delete event.input.offset;
      delete event.input.limit;
      return;
    }
    return { block: true, reason: "read can only open this recipe's skills" };
  });
}
