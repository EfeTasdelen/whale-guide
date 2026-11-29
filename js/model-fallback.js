/* Keeps the live agents answering when a free model is busy.

   Free tiers (Google AI Studio, Groq) often answer HTTP 503 "high demand" or 429 "quota",
   and each model has its own limits. This wraps the browser's fetch for model calls
   (POST <provider>/chat/completions): on such an answer it waits a moment and tries
   again, then tries the provider's other suitable models, read from the provider's own
   /models list with the visitor's key. The key goes only to the provider the visitor
   chose, exactly as the runtime sends it. A model that answers is remembered for the
   rest of the visit. The runtime itself (runtime/) is unchanged. */

const RETRY_STATUS = new Set([429, 500, 502, 503, 504]);
const MAX_ATTEMPTS = 6;
const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

// Text-and-tool models worth trying, best first. Anything for images, speech, embeddings
// or live audio is left out.
const SKIP = /image|tts|audio|speech|embed|live|whisper|guard|robotics|computer|vision|learnlm|aqa|veo|imagen|thinking-exp/i;

function versionOf(id) {
  const m = String(id).match(/(\d+(?:\.\d+)?)/);
  return m ? Number(m[1]) : 0;
}

function rank(ids, host) {
  let picked;
  if (host.includes("googleapis.com")) {
    // Stable Gemini Flash and Flash-Lite first, then previews.
    picked = ids.filter((id) => /gemini-[\d.]+-flash/.test(id) && !SKIP.test(id));
  } else if (host.includes("groq.com")) {
    picked = ids.filter((id) => /gpt-oss|llama|qwen|kimi/i.test(id) && !SKIP.test(id));
  } else {
    picked = ids.filter((id) => !SKIP.test(id));
  }
  const score = (id) => versionOf(id) * 10
    - (/preview|exp/i.test(id) ? 5 : 0)
    - (/lite|8b|mini|small/i.test(id) ? 1 : 0);
  return picked.sort((a, b) => score(b) - score(a));
}

export function installModelFallback() {
  if (window.__deepwatchFallback) return;
  window.__deepwatchFallback = true;
  const originalFetch = window.fetch.bind(window);
  const workingModel = new Map(); // provider base URL -> model that last answered
  const modelLists = new Map(); // provider base URL -> promise of ranked model ids

  function candidates(base, headers) {
    if (!modelLists.has(base)) {
      const auth = headers && (headers.Authorization || headers.authorization);
      const promise = originalFetch(`${base}/models`, { headers: auth ? { Authorization: auth } : {} })
        .then((r) => (r.ok ? r.json() : { data: [] }))
        .then((j) => rank((j.data || []).map((m) => m.id), new URL(base).host))
        .catch(() => []);
      modelLists.set(base, promise);
    }
    return modelLists.get(base);
  }

  window.fetch = async function fetchWithFallback(input, init) {
    const url = typeof input === "string" ? input : input instanceof URL ? input.href : null;
    if (!url || !url.endsWith("/chat/completions") || !init || init.method !== "POST" || typeof init.body !== "string") {
      return originalFetch(input, init);
    }
    // This site's own proxy (backend/llm_proxy.py) retries and switches models itself
    if (new URL(url, location.href).origin === location.origin && new URL(url, location.href).pathname.startsWith("/api/llm/")) {
      return originalFetch(input, init);
    }
    let body;
    try { body = JSON.parse(init.body); } catch { return originalFetch(input, init); }
    const base = url.slice(0, -"/chat/completions".length);
    const tried = [];
    let model = workingModel.get(base) || body.model;
    let response;
    for (let attempt = 0; attempt < MAX_ATTEMPTS; attempt += 1) {
      if (init.signal && init.signal.aborted) break;
      response = await originalFetch(url, { ...init, body: JSON.stringify({ ...body, model }) });
      if (response.ok) {
        if (model !== body.model) console.info(`[Deepwatch] ${body.model} was busy, answered with ${model}.`);
        workingModel.set(base, model);
        return response;
      }
      if (!RETRY_STATUS.has(response.status)) return response;
      tried.push(model);
      // Same model once more after a short pause, then the next model on the list.
      const triedTwice = tried.filter((m) => m === model).length >= 2;
      const next = triedTwice || response.status === 429
        ? (await candidates(base, init.headers)).find((m) => !tried.includes(m))
        : model;
      if (!next) break;
      if (next === model) await wait(1200 * (attempt + 1));
      else console.info(`[Deepwatch] ${model} answered ${response.status}, trying ${next}.`);
      workingModel.delete(base);
      model = next;
    }
    return response;
  };
}
