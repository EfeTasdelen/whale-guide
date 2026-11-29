/* Action receipts in the chat (design pass 2, 2026-11-28).
   When an agent changes the page through a site action, a small line appears in the conversation saying what it did,
   for example "Map · 4 spots for Blue whale". Clicking it scrolls to that part of the page.
   Used by the live agents (site-actions.js) and by the scripted demo (js/chat.js). Read-only actions add nothing. */
(function () {
  const D = window.WHALES;
  const name = (id) => (window.Page.speciesById[id] || {}).name || id;
  const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
  const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  const ICON = {
    filter: '<path d="M4 6h16M7 12h10M10 18h4"/>',
    card: '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6"/>',
    sound: '<path d="M4 10v4M8 7v10M12 4v16M16 8v8M20 11v2"/>',
    map: '<path d="M12 21s-6-5.3-6-10a6 6 0 0 1 12 0c0 4.7-6 10-6 10Z"/><circle cx="12" cy="11" r="2"/>',
  };

  // What each action did, in a few words, and where it happened on the page
  const RECEIPT = {
    filterSpecies(input, r) {
      const n = (r.visibleSpecies || []).length;
      return { icon: 'filter', label: 'Filtered cards', text: n === D.species.length ? 'all species shown' : `${n} of ${D.species.length} species`, target: () => document.getElementById('species') };
    },
    goToSpecies(input) {
      return { icon: 'card', label: 'Opened card', text: name(input.speciesId), target: () => document.getElementById('species-' + input.speciesId) };
    },
    playSound(input, r) {
      if (r && r.stopped) return { icon: 'sound', label: 'Sound', text: 'stopped' };
      return { icon: 'sound', label: 'Playing', text: `${name(input.speciesId)} · ${(r && r.sound ? r.sound : 'recording').toLowerCase()}`, target: () => document.getElementById('species-' + input.speciesId) };
    },
    showOnMap(input, r) {
      const n = (r.spots || []).length;
      const bits = [plural(n, 'spot')];
      if (input.speciesId) bits.push(`for ${name(input.speciesId)}`);
      if (input.month) bits.push(`in ${MONTHS[input.month - 1]}`);
      if (input.ethicsOnly) bits.push('with good rules');
      return { icon: 'map', label: 'Map', text: bits.join(' '), target: () => document.getElementById('map') };
    },
    showSightings(input, r) {
      return { icon: 'map', label: 'Map', text: `${(r.shown || 0).toLocaleString('en')} real sightings of ${name(input.speciesId)} (GBIF)`, target: () => document.getElementById('map') };
    },
  };

  function list() {
    const live = document.getElementById('chat')?.dataset.mode === 'live';
    return live ? document.getElementById('ns-msgs') : document.getElementById('messages');
  }

  function add(action, input = {}, result = {}) {
    const make = RECEIPT[action];
    const box = list();
    if (!make || !box) return;
    let r;
    try { r = make(input, result || {}); } catch (e) { return; }
    const el = document.createElement('button');
    el.type = 'button';
    el.className = 'receipt';
    el.title = r.target ? 'Show it on the page' : '';
    el.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">${ICON[r.icon]}</svg><b>${r.label}</b><span>${r.text}</span>`;
    if (r.target) el.addEventListener('click', () => {
      const t = r.target();
      if (t) t.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
    else el.disabled = true;
    box.append(el);
    box.scrollTop = box.scrollHeight;
  }

  window.AgentReceipts = { add };
})();
