/* Real whale sounds on the species cards (NOAA recordings, copied into audio/).
   One sound plays at a time. Agents can start one too, through the "playSound" site action.

   While a sound plays, a live spectrogram opens under its button: time runs right to left, low sounds sit at the
   bottom and high sounds at the top, brighter means louder (design pass 2, 2026-11-28).
   The browser can only analyse sounds from this site's own address, so every recording lives in audio/.
   A recording from anywhere else still plays, just without the picture. */
(function () {
  const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const plain = new Audio();      // plays sounds from other sites (never analysed: that would silence them)
  const analysed = new Audio();   // plays this site's own sounds, wired to the spectrogram
  plain.preload = analysed.preload = 'none';
  let audio = analysed;
  let currentId = null;

  function buttonsFor(id) { return document.querySelectorAll(`[data-sound="${id}"]`); }
  function setState(id, state) {   // state: '' | 'loading' | 'playing' | 'error'
    buttonsFor(id).forEach((b) => {
      b.dataset.state = state;
      b.setAttribute('aria-pressed', String(state === 'playing' || state === 'loading'));
      const s = window.Page.speciesById[id].sound;
      b.querySelector('.listen-text').textContent =
        state === 'playing' ? 'Playing…' : state === 'loading' ? 'Loading…' : state === 'error' ? 'Could not load the sound' : `Listen: ${s.label.toLowerCase()}`;
    });
    if (state === 'playing') Spectro.start(id); else Spectro.stop();
  }

  function stop() {
    if (!currentId) return;
    audio.pause();
    setState(currentId, '');
    currentId = null;
  }

  const sameSite = (url) => new URL(url, location.href).origin === location.origin;

  /* Plays the sound of one species. Resolves with what is playing, or rejects if the sound cannot load. */
  function play(id) {
    const s = window.Page.speciesById[id];
    if (!s || !s.sound) return Promise.reject(new Error(`No recording for ${id}`));
    if (currentId === id && !audio.paused) { stop(); return Promise.resolve({ stopped: id }); }
    stop();
    currentId = id;
    setState(id, 'loading');
    const go = (el) => {
      if (currentId !== id) return Promise.resolve({ stopped: id });
      audio = el;
      audio.src = s.sound.url;
      return audio.play().then(() => {
        setState(id, 'playing');
        return { playing: id, name: s.name, sound: s.sound.label, note: s.sound.note, credit: s.sound.credit };
      }).catch((err) => {
        setState(id, 'error');
        currentId = null;
        setTimeout(() => setState(id, ''), 3000);
        throw err;
      });
    };
    const wantPicture = sameSite(s.sound.url) && !reduceMotion && Spectro.ready();
    if (!wantPicture) return go(plain);
    // A sleeping audio graph would play the analysed sound silently, so wake it first, or fall back to plain playback
    if (Spectro.running()) return go(analysed);
    return Spectro.wake().then((ok) => go(ok ? analysed : plain));
  }

  [plain, analysed].forEach((el) => {
    el.addEventListener('ended', () => { if (el === audio) stop(); });
    el.addEventListener('error', () => {
      if (el !== audio || !currentId) return;
      const id = currentId; currentId = null; setState(id, 'error'); setTimeout(() => setState(id, ''), 3000);
    });
  });

  /* ---------- Live spectrogram ---------- */
  const Spectro = (() => {
    let ctx = null, analyser = null, bins = null, canvas = null, g = null, raf = 0, accent = '#4ff0ff';
    const LOW = 20, HIGH = 12000;   // shown frequency range in Hz, on a log scale like the ear hears it

    // The audio graph can only start after a click (browser autoplay rules). Until then sounds play without the picture.
    function ready() {
      if (ctx) return ctx.state === 'running';
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return false;
      try {
        ctx = new AC();
        analyser = ctx.createAnalyser();
        analyser.fftSize = 4096;
        analyser.smoothingTimeConstant = 0.2;
        analyser.minDecibels = -90;
        analyser.maxDecibels = -10;
        bins = new Uint8Array(analyser.frequencyBinCount);
        ctx.createMediaElementSource(analysed).connect(analyser);
        analyser.connect(ctx.destination);
        ctx.resume();
      } catch (e) { ctx = { state: 'broken' }; return false; }
      return ctx.state === 'running' || ctx.state === 'suspended';
    }
    // a click anywhere wakes the audio graph, so it is running before the first sound
    document.addEventListener('pointerdown', () => { if (ctx && ctx.resume && ctx.state === 'suspended') ctx.resume(); }, true);

    function start(id) {
      stop();
      if (audio !== analysed || !analyser) return;
      const card = document.getElementById('species-' + id);
      const button = card && card.querySelector('[data-sound]');
      if (!button) return;
      const wrap = document.createElement('div');
      wrap.className = 'spectro';
      wrap.setAttribute('aria-hidden', 'true');
      wrap.innerHTML = '<canvas></canvas><span class="spectro-key"><i>high</i><i>low</i></span><span class="spectro-label">Live sound picture</span>';
      button.after(wrap);
      canvas = wrap.querySelector('canvas');
      accent = getComputedStyle(card).getPropertyValue('--zone-accent').trim() || accent;
      const ratio = Math.min(devicePixelRatio || 1, 2);
      canvas.width = Math.round(canvas.clientWidth * ratio) || 600;
      canvas.height = Math.round(canvas.clientHeight * ratio) || 120;
      g = canvas.getContext('2d');
      requestAnimationFrame(() => wrap.classList.add('open'));
      draw();
    }

    function draw() {
      raf = requestAnimationFrame(draw);
      if (!g || document.hidden) return;
      analyser.getByteFrequencyData(bins);
      const w = canvas.width, h = canvas.height, step = Math.max(2, Math.round(w / 260));
      // scroll the picture to the left; "copy" replaces the old pixels instead of piling the image on top of itself
      g.globalCompositeOperation = 'copy';
      g.drawImage(canvas, -step, 0);
      g.globalCompositeOperation = 'source-over';
      g.clearRect(w - step, 0, step, h);
      const nyquist = ctx.sampleRate / 2, n = bins.length;
      const ln = Math.log(HIGH / LOW);
      for (let y = 0; y < h; y += 2) {
        const hz = LOW * Math.exp((1 - y / h) * ln);   // top of the canvas = high pitch
        const v = bins[Math.min(n - 1, Math.round((hz / nyquist) * n))] / 255;
        if (v < 0.2) continue;   // leave the quiet background noise out
        g.globalAlpha = Math.min(1, Math.pow(v, 1.7) * 1.8);
        g.fillStyle = v > 0.9 ? '#ffffff' : accent;
        g.fillRect(w - step, y, step, 2);
      }
      g.globalAlpha = 1;
    }

    function stop() {
      cancelAnimationFrame(raf); raf = 0; g = null;
      document.querySelectorAll('.spectro').forEach((el) => {
        el.classList.remove('open');
        setTimeout(() => el.remove(), 350);
      });
    }

    const running = () => !!ctx && ctx.state === 'running';
    // resolves true once the audio graph runs, false if the browser keeps it asleep
    function wake() {
      if (!ctx || !ctx.resume) return Promise.resolve(false);
      return Promise.race([
        ctx.resume().then(() => ctx.state === 'running', () => false),
        new Promise((r) => setTimeout(() => r(false), 800)),
      ]);
    }

    return { ready, running, wake, start, stop };
  })();

  document.addEventListener('click', (e) => {
    const b = e.target.closest('[data-sound]');
    if (b) { e.stopPropagation(); play(b.dataset.sound).catch(() => {}); }
  });

  window.WhaleSound = { play, stop };
})();
