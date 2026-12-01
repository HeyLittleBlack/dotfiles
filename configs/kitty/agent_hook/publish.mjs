import { spawnSync } from "node:child_process"
import { fileURLToPath } from "node:url"

const script = fileURLToPath(new URL("./publish.py", import.meta.url))

export function publish(agent, status, session) {
  if (!process.env.KITTY_WINDOW_ID || !process.env.KITTY_LISTEN_ON) return
  const args = [script, agent, status]
  if (session !== undefined) args.push(session || "", String(process.pid))
  spawnSync("python3", args, { stdio: "ignore", timeout: 2500 })
}
