import type { ExtensionAPI } from "@earendil-works/pi-coding-agent"
import { publish } from "../publish.mjs"

export default function (pi: ExtensionAPI) {
  let outcome = "Done"
  pi.on("session_start", (_event, ctx) => publish("pi", "Ready", ctx.sessionManager.getSessionFile() ?? null))
  pi.on("before_agent_start", () => publish("pi", "Running"))
  pi.on("agent_end", (event) => {
    const reply = event.messages.findLast((message) => message.role === "assistant")
    outcome = reply?.stopReason === "aborted" ? "Cancelled" : reply?.stopReason === "error" ? "Failed" : "Done"
  })
  pi.on("agent_settled", () => publish("pi", outcome))
  pi.on("session_shutdown", () => publish("pi", "", null))
}
