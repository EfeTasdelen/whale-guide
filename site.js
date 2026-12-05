// Boots the agent runtime (runtime/) in the chat panel and connects it to the page.
// Loaded with <script type="module" src="site.js">, after the page's classic scripts.
//
// The chat panel has two modes:
// - "Live AI": the real agent network (deepwatch.network.json) run by the runtime, on the
//   model and key the visitor chooses in AI model settings.
// - "Scripted demo": the older keyword demo in js/chat.js. It needs no key, so it is shown
//   until the visitor has one, and whenever the runtime fails to load.
// The agent network drawing (js/agentnet.js) follows the runtime's trace events, so it
// shows the agents and site actions that really run.

const AGENT_IDS = {
  guide: "guide",
  species_expert: "species-expert",
  trip_planner: "trip-planner",
  conservation_expert: "conservation-expert",
  // Flukeline's front agent, run here after the visitor allows the contact.
  flukeline_assistant: "tour-agent",
};

export class AssistantMount {
  static GREETING = "Hi, I'm the Guide. Ask me about any of the twelve whales here, where and when to watch them, or how to choose an ethical tour. I can also filter the cards, show spots on the map and play real whale sounds.";

  // No site action is irreversible, so the runtime never needs a confirmation dialog.
  static DIALOGS = {};

  static async start() {
    const status = document.querySelector("#assistant-status");
    const siteBase = new URL("./", import.meta.url).href;
    AssistantMount.bindModes();
    try {
      // Retry busy free models and fall back to the provider's other models.
      const { installModelFallback } = await import("./js/model-fallback.js");
      installModelFallback();
      const { boot } = await import("./runtime/index.js");
      const booted = await boot("#agent-app", {
        originUrl: siteBase,
        sandboxWorkerUrl: new URL("runtime/sandbox-worker.js", siteBase).href,
      });
      const engine = booted.engine;
      AssistantMount.engine = engine;
      AssistantMount.followTrace(engine.trace);
      // A key is needed unless the site pays for the default model (llm_router.publisher_funded)
      // or the visitor already saved one.
      const hasKey = Boolean(engine.byokKey) && engine.byokKey !== "demo";
      const siteFunded = engine.top?.manifest?.llm_router?.publisher_funded === true;
      const needsKey = !engine.mockLLM && !hasKey && !siteFunded;
      document.querySelector("#mode-live").disabled = false;
      if (needsKey) {
        status.textContent = "The live agents need a free AI key. Open Live AI to add one. Until then, this is the scripted demo.";
        AssistantMount.setMode("demo");
      } else {
        status.textContent = "Live agents connected.";
        AssistantMount.greet();
        AssistantMount.setMode("live");
      }
      return engine;
    } catch (error) {
      // The page and the scripted demo keep working without the runtime.
      status.textContent = `The live agents could not load (${error && error.message ? error.message : error}). The scripted demo still works.`;
      console.error("Assistant startup failed", error);
      AssistantMount.setMode("demo");
      return null;
    }
  }

  /** Switch the chat panel between the live agents and the scripted demo. */
  static setMode(mode) {
    const live = mode === "live";
    document.querySelector("#agent-app").hidden = !live;
    document.querySelector("#demo-chat").hidden = live;
    document.querySelector("#mode-live").setAttribute("aria-selected", String(live));
    document.querySelector("#mode-demo").setAttribute("aria-selected", String(!live));
    document.querySelector("#chat").dataset.mode = mode;
  }

  static bindModes() {
    document.querySelector("#mode-live").addEventListener("click", () => AssistantMount.setMode("live"));
    document.querySelector("#mode-demo").addEventListener("click", () => AssistantMount.setMode("demo"));
    // The gear opens the runtime's AI model settings.
    document.querySelector("#settings-open").addEventListener("click", () => {
      if (!AssistantMount.engine) {
        // Nothing to set up: say why, next to the tabs.
        const status = document.querySelector("#assistant-status");
        status.hidden = false;
        status.classList.remove("flash");
        void status.offsetWidth;
        status.classList.add("flash");
        return;
      }
      AssistantMount.setMode("live");
      const settings = document.querySelector("#agent-app details.ns-settings");
      if (settings) {
        settings.open = true;
        settings.scrollIntoView({ block: "nearest" });
      }
    });
  }

  static greet() {
    const first = document.querySelector("#ns-msgs .ns-msg.bot");
    if (first) first.textContent = AssistantMount.GREETING;
  }

  /**
   * Drive the network drawing from the runtime's trace: an agent span lights its node
   * (with a pulse along the link from the agent that called it), and a website_* tool
   * call flashes the site action's name.
   */
  static followTrace(trace) {
    const net = window.AgentNet;
    if (!net || !trace) return;
    const agentOfSpan = new Map();
    trace.addEventListener("event", (e) => {
      const ev = e.detail;
      if (ev.kind === "consent" && ev.decision === "declined") {
        net.consent("denied");
        return;
      }
      if (ev.kind === "agent" && ev.phase === "start") {
        const id = AGENT_IDS[ev.agent];
        if (!id) return;
        if (id === "tour-agent") net.consent("allowed");
        agentOfSpan.set(ev.id, id);
        const caller = agentOfSpan.get(AssistantMount.parentAgentSpan(trace, ev.parent));
        if (caller && caller !== id) net.pass(caller, id);
        else net.activate(id);
      } else if (ev.kind === "agent" && ev.phase === "end") {
        const id = agentOfSpan.get(ev.id);
        const caller = agentOfSpan.get(AssistantMount.parentAgentSpan(trace, ev.parent));
        if (id && caller && caller !== id) net.pass(id, caller);
      } else if (ev.kind === "tool" && ev.phase === "end" && String(ev.tool).startsWith("website_")) {
        net.action(ev.tool.slice("website_".length), ev.status !== "error");
      }
    });
  }

  /** Walk up from a span to the nearest agent span. */
  static parentAgentSpan(trace, spanId) {
    let id = spanId;
    while (id) {
      const span = trace.spans.get(id);
      if (!span) return null;
      if (span.kind === "agent") return id;
      id = span.parent;
    }
    return null;
  }
}

if (typeof window !== "undefined") {
  await AssistantMount.start();
}
