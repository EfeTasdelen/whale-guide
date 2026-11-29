// Registers Deepwatch's site actions with the agent runtime (runtime/).
// agent-manifest.json loads this module through "actions.module". Only the names in
// "actions.agentTools" become model tools, called website_<name>.
//
// Every action wraps the same function the page's own buttons use (js/actions.js,
// window.SiteActions.run), so the assistant and the page follow one set of rules.
// The page scripts are classic scripts that run before this module, so their globals
// (window.WHALES, window.Page, window.SiteActions) are ready here.

const D = window.WHALES;
const speciesIds = D.species.map((s) => s.id);
const soundIds = D.species.filter((s) => s.sound).map((s) => s.id);
const regionIds = D.regions.map((r) => r.id);

/**
 * Run one of the page's own actions and turn its result into a tool result.
 * A refusal becomes {ok: false, reason} and changes nothing.
 */
async function runPageAction(name, input) {
  const out = await window.SiteActions.run(name, input);
  if (!out.ok) return { ok: false, reason: out.error };
  // Show what the agent just did as a small line in the chat (js/receipts.js)
  window.AgentReceipts?.add(name, input, out.result);
  return { ok: true, ...out.result };
}

const month = {
  type: "integer",
  minimum: 1,
  maximum: 12,
  description: "Month number, 1 = January. Leave out for any month.",
};

class DeepwatchActions {
  static registerActions(actions) {
    for (const definition of DeepwatchActions.definitions()) actions.register(definition);
  }

  static definitions() {
    return [
      {
        name: "listSpecies",
        description: "Read the list of the 12 species on this site: id, name, scientific name, baleen or toothed, IUCN status, depth zone and length. Call it first when you need a species id or want to compare species. Does not change the page.",
        effect: "read",
        inputSchema: { type: "object", additionalProperties: false, properties: {} },
        execute: () => ({
          species: D.species.map((s) => ({
            id: s.id,
            name: s.name,
            scientificName: s.scientificName,
            teeth: s.teeth,
            status: s.status,
            statusName: D.conservationCodes[s.status],
            depthZone: s.depthZone,
            lengthMeters: `${s.length.min}-${s.length.max}`,
            hasSound: Boolean(s.sound),
          })),
          today: new Date().toISOString().slice(0, 10),
        }),
      },
      {
        name: "getSpeciesInfo",
        description: "Read the facts about one species: length, weight, diet, dive depth, conservation status, summary, fun fact, watching spots with their months, and sources. Does not change the page.",
        effect: "read",
        inputSchema: {
          type: "object",
          additionalProperties: false,
          required: ["speciesId"],
          properties: { speciesId: { type: "string", enum: speciesIds, description: "Species id from website_listSpecies." } },
        },
        execute: (args) => runPageAction("getSpeciesInfo", args),
      },
      {
        name: "getSpotEthics",
        description: "Read how ethical whale watching is at a spot: rating (good, caution or concern), reason, a tip for choosing a tour and sources. Without regionId, returns every spot's id, name and rating. Does not change the page.",
        effect: "read",
        inputSchema: {
          type: "object",
          additionalProperties: false,
          properties: { regionId: { type: "string", enum: regionIds, description: "Spot id from a species' sightings or from this tool without arguments." } },
        },
        execute: (args) => runPageAction("getSpotEthics", args),
      },
      {
        name: "filterSpecies",
        description: "Call it only when the visitor wants to see the species cards filtered. Filters the cards by feeding type, IUCN status and watching month; filters you leave out are cleared. Returns the ids of the species still shown.",
        effect: "write",
        inputSchema: {
          type: "object",
          additionalProperties: false,
          properties: {
            teeth: { type: "string", enum: ["baleen", "toothed"], description: "Leave out for both." },
            status: { type: "array", items: { type: "string", enum: ["CR", "EN", "VU", "LC", "DD"] }, maxItems: 5, description: "IUCN codes to keep. Leave out for all." },
            month,
          },
        },
        execute: (args) => runPageAction("filterSpecies", {
          teeth: args.teeth || "",
          status: args.status || [],
          month: args.month ?? null,
        }),
      },
      {
        name: "goToSpecies",
        description: "Scrolls the page to a species card, highlights it and sends that whale swimming across the screen. Use it when the visitor asks to see or show a species.",
        effect: "write",
        inputSchema: {
          type: "object",
          additionalProperties: false,
          required: ["speciesId"],
          properties: { speciesId: { type: "string", enum: speciesIds, description: "Species id from website_listSpecies." } },
        },
        execute: (args) => runPageAction("goToSpecies", args),
      },
      {
        name: "playSound",
        description: "Plays a real NOAA underwater recording of a species, when the visitor asks to hear it. Only species with hasSound true have one. Returns what is playing and how it was recorded.",
        effect: "write",
        inputSchema: {
          type: "object",
          additionalProperties: false,
          required: ["speciesId"],
          properties: { speciesId: { type: "string", enum: soundIds, description: "Species id with a recording." } },
        },
        execute: (args) => runPageAction("playSound", args),
      },
      {
        name: "showOnMap",
        description: "Shows watching spots on the world map: where a species can be seen, a single spot, or spots active in a month. ethicsOnly keeps only spots rated good. Returns the spots shown with their ethics rating.",
        effect: "write",
        inputSchema: {
          type: "object",
          additionalProperties: false,
          properties: {
            speciesId: { type: "string", enum: speciesIds, description: "Species id, or leave out for all species." },
            regionId: { type: "string", enum: regionIds, description: "One spot id, or leave out." },
            month,
            ethicsOnly: { type: "boolean", description: "true keeps only spots rated good." },
          },
        },
        execute: (args) => runPageAction("showOnMap", args),
      },
      {
        name: "showSightings",
        description: "Loads real recent sightings of a species from GBIF and draws them on the map. Returns how many were shown, the total on GBIF and a small sample.",
        effect: "write",
        inputSchema: {
          type: "object",
          additionalProperties: false,
          required: ["speciesId"],
          properties: {
            speciesId: { type: "string", enum: speciesIds, description: "Species id from website_listSpecies." },
            limit: { type: "integer", minimum: 1, maximum: 300, description: "How many records to draw. Default 300." },
          },
        },
        execute: (args) => runPageAction("showSightings", args),
      },
    ];
  }
}

export const registerActions = DeepwatchActions.registerActions;
