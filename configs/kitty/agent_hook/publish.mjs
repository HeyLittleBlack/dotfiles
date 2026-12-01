import { spawnSync } from "node:child_process"
import { fileURLToPath } from "node:url"

const script = fileURLToPath(new URL("./publish.py", import.meta.url))

export function publish(agent, status) {
  if (!process.env.KITTY_WINDOW_ID || !process.env.KITTY_LISTEN_ON) return
  spawnSync("python3", [script, agent, status], { stdio: "ignore", timeout: 2500 })
}
