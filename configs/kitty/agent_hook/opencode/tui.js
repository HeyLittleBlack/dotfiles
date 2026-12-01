import { publish } from "../publish.mjs"

const states = {
  "session.execution.started": "Running",
  "session.execution.succeeded": "Done",
  "session.execution.failed": "Failed",
  "session.execution.interrupted": "Cancelled",
}

export default {
  id: "kitty.agent-hook",
  setup(api) {
    if (!process.env.KITTY_WINDOW_ID || !process.env.KITTY_LISTEN_ON) return

    let current
    function syncSelection() {
      const route = api.ui.router.current()
      const session = route.type === "session" ? route.sessionID : null
      if (session !== current) {
        current = session
        publish("opencode", session && api.data.session.status(session) === "running" ? "Running" : "Ready", session)
      }
    }

    const unsubscribe = api.data.listen(({ details }) => {
      const status = states[details.type]
      if (!status) return
      syncSelection()
      if (details.data.sessionID === current) publish("opencode", status)
    })
    syncSelection()
    const poll = setInterval(syncSelection, 250)
    return () => {
      unsubscribe()
      clearInterval(poll)
      publish("opencode", "", null)
    }
  },
}
