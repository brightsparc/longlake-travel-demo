/**
 * Pi's footer in `make pi`, with Recipes' "⧈ Introspection <skill> · <time>" status shown as
 * "Long Lake <skill> · <time>". Until Recipes lets a recipe name itself
 * (introspection-org/recipes#710, docs/design/briefs/recipes-brand.md).
 *
 * Two lines: the folder, model and spend; then the extensions' statuses.
 */
import { homedir } from "node:os";
import type { AssistantMessage } from "@earendil-works/pi-ai";
import type { ExtensionAPI, ExtensionContext } from "@earendil-works/pi-coding-agent";

const RECIPES_STATUS = "recipe-step";
// Terminal colour codes, removed so the status line is one colour.
const ANSI = /\x1b\[[0-9;]*m/g;

export default function footer(pi: ExtensionAPI) {
  let set = false;
  const setFooter = (_event: unknown, ctx: ExtensionContext) => {
    if (set || !ctx.hasUI) return;
    set = true;
    ctx.ui.setFooter((_tui, theme, data) => ({
      invalidate() {},
      render(width: number) {
        let cost = 0;
        for (const entry of ctx.sessionManager.getBranch()) {
          if (entry.type === "message" && entry.message.role === "assistant") {
            cost += (entry.message as AssistantMessage).usage.cost.total;
          }
        }
        const folder = ctx.cwd.replace(homedir(), "~");
        const about = [folder, ctx.model?.id, `$${cost.toFixed(3)}`].filter(Boolean).join(" • ");
        const statuses = [...data.getExtensionStatuses()].map(([key, text]) => {
          const plain = text.replace(ANSI, "");
          return key === RECIPES_STATUS ? plain.replace("⧈ Introspection", "Long Lake") : plain;
        });
        // The folder line is dim, as in Pi's own footer; the statuses in the normal text colour.
        const lines = [theme.fg("dim", about.slice(0, width))];
        if (statuses.length) lines.push(theme.fg("text", statuses.join(" · ").slice(0, width)));
        return lines;
      },
    }));
  };
  // Whichever comes first once this extension is loaded: a recipe's extensions can load after
  // session_start, but the session is named and the MCP servers connect after that.
  pi.on("session_start", setFooter);
  pi.on("session_info_changed", setFooter);
  pi.on("mcp_servers_change", setFooter);
  pi.on("model_select", setFooter);
  pi.on("before_agent_start", setFooter);
  // /new, /resume and /fork end this session: set the footer again for the next one.
  pi.on("session_shutdown", () => {
    set = false;
  });
}
