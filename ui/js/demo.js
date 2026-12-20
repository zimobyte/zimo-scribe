'use strict';
/* Demo backend: lets the whole interface run in a normal browser (design review, screenshots, tests).
   Enabled with ?demo or automatically when the Python bridge never shows up. Nothing here is used in the real app.
   Scenes (query string): upd=none|available|required|locked  jobs=none|running|error|mixed  empty=1  first=1  lang=fa  theme=light|dark */
(function () {
  const Q = new URLSearchParams(location.search);
  const now = () => Date.now() / 1000;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const mk = (a, b, text) => {
    const ws = text.split(/\s+/).filter(Boolean), tot = ws.reduce((n, x) => n + x.length + 1, 0); let at = a;
    const w = ws.map((x) => { const d = (b - a) * 0.96 * (x.length + 1) / tot, r = [+at.toFixed(2), +(at + d * 0.9).toFixed(2), x, (x.length > 6 && x.length % 3 === 0) ? 0.31 : 0.97]; at += d; return r; });
    return { start: a, end: b, text, speaker: null, w };
  };

  const EN = [[0, 8, "Welcome back! Today we're looking at how a computer can listen to speech and turn it into written words."],
    [8, 17, "It sounds like magic, but it's really a chain of small, understandable steps that happen in a fraction of a second."],
    [17, 27, 'First, the sound is captured as a wave. Your voice makes air vibrate, and a microphone turns that vibration into numbers.'],
    [27, 38, 'Those numbers are chopped into tiny slices, about a hundredth of a second each, and every slice is described by its pitch and shape.'],
    [38, 49, 'Next comes the clever part: a neural network that has heard hundreds of thousands of hours of speech in many languages.'],
    [49, 60, 'It has learned which patterns of sound usually belong to which words, even with accents, background noise, and fast talking.'],
    [60, 72, "Modern models like Whisper don't just match sounds. They also predict which word makes sense next, like a very good autocomplete."],
    [72, 84, "That's why they can fix a mumbled word using the sentences around it. Context is a huge part of the trick."],
    [84, 95, 'Now, a common question: does this need the internet? Not anymore. The model can run entirely on your own computer.'],
    [95, 107, 'That means your recordings never leave your machine, which matters for interviews, meetings, and private conversations.'],
    [107, 118, 'The trade-off is speed. A bigger model is more accurate but slower, so most people pick a balanced one.'],
    [118, 130, 'On a normal laptop, a balanced model usually works faster than real time. A ten minute video takes about three or four minutes.'],
    [130, 142, "Let's talk about mistakes. Names, brand words, and technical terms are the hardest. That's why an editor matters."],
    [142, 155, 'You read along while the audio plays, fix a word, and everything stays in sync with the timestamps.'],
    [155, 168, 'Once the text is clean, you can do much more: summarize it, translate it, or turn it into a blog post.'],
    [168, 180, 'A good habit is to ask questions about the video. Where did they mention pricing? What was the main advice?'],
    [180, 192, "That's it for today. If this helped, try it on your own recordings, and see you in the next one."]];
  const ES = ['¡Bienvenido de nuevo! Hoy veremos cómo un ordenador puede escuchar el habla y convertirla en palabras escritas.',
    'Parece magia, pero en realidad es una cadena de pasos pequeños y comprensibles que ocurren en una fracción de segundo.',
    'Primero, el sonido se captura como una onda. Tu voz hace vibrar el aire y un micrófono convierte esa vibración en números.',
    'Esos números se cortan en rebanadas diminutas, de una centésima de segundo, y cada una se describe por su tono y su forma.',
    'Luego llega la parte ingeniosa: una red neuronal que ha escuchado cientos de miles de horas de habla en muchos idiomas.',
    'Ha aprendido qué patrones de sonido suelen corresponder a qué palabras, incluso con acentos, ruido de fondo y habla rápida.',
    'Los modelos modernos como Whisper no solo emparejan sonidos. También predicen qué palabra tiene sentido a continuación.',
    'Por eso pueden corregir una palabra mal pronunciada usando las frases de alrededor. El contexto es clave.',
    'Ahora, una pregunta común: ¿necesita internet? Ya no. El modelo puede funcionar por completo en tu propio ordenador.',
    'Eso significa que tus grabaciones nunca salen de tu máquina, algo importante para entrevistas, reuniones y conversaciones privadas.',
    'La contrapartida es la velocidad. Un modelo más grande es más preciso pero más lento, así que la mayoría elige uno equilibrado.',
    'En un portátil normal, un modelo equilibrado suele ir más rápido que el tiempo real. Un vídeo de diez minutos tarda tres o cuatro.',
    'Hablemos de los errores. Los nombres, las marcas y los términos técnicos son lo más difícil. Por eso importa un editor.',
    'Lees mientras suena el audio, corriges una palabra y todo se mantiene sincronizado con las marcas de tiempo.',
    'Cuando el texto está limpio puedes hacer mucho más: resumirlo, traducirlo o convertirlo en una entrada de blog.',
    'Un buen hábito es hacer preguntas sobre el vídeo. ¿Dónde mencionaron los precios? ¿Cuál fue el consejo principal?',
    'Eso es todo por hoy. Si te ha servido, pruébalo con tus propias grabaciones. ¡Hasta el próximo!'];
  const FA = [[0, 6, 'Hola y bienvenidos. Hoy vamos a ver cómo un ordenador escucha la voz y la convierte en texto escrito.'],
    [6, 14, 'Parece magia, pero en realidad es una cadena de pasos pequeños y fáciles de entender.'],
    [14, 23, 'Primero, el sonido se captura como una onda y el micrófono convierte la vibración del aire en números.'],
    [23, 31, 'Después, una red neuronal que ha escuchado miles de horas de voz transforma esos patrones en palabras.']];
  const CHAPTERS = [{ t: 0, title: 'Intro' }, { t: 17, title: 'From sound to numbers' }, { t: 38, title: 'The neural network' }, { t: 84, title: 'Running offline' }, { t: 130, title: 'Fixing mistakes' }, { t: 155, title: 'What you can do with the text' }];
  const SUMMARY = `**TL;DR:** Speech-to-text turns sound into numbers, then a neural network that has "heard" a huge amount of speech predicts the words. It can run fully offline on your own computer, so recordings stay private. A quick edit pass fixes names and technical terms.

- [00:17] Your voice becomes numbers: a microphone captures the sound wave, which is sliced into tiny pieces.
- [00:38] A neural network trained on hundreds of thousands of hours matches sound patterns to words.
- [01:00] Modern models also predict the next word from context, which fixes mumbled words.
- [01:24] No internet needed: the model runs on your own PC, so nothing is uploaded.
- [01:47] Bigger models are more accurate but slower; a balanced one is the sweet spot.
- [02:10] Names and technical terms are the hardest. Editing while the audio plays keeps everything in sync.`;
  const SIMPLE = `Computers can now turn speech into text by themselves.

First they turn your voice into numbers. Then a smart program, trained on a huge amount of speech, guesses the words. It also looks at the sentence around a word to guess better.

All of this can happen on your own computer, with no internet, so your recordings stay private. Bigger programs are more accurate but slower. Names are the hardest, so you can fix them in the editor.`;
  const POINTS = `- Speech becomes numbers, then a neural network guesses the words [00:17]
- Context helps fix mumbled words [01:00]
- It works fully offline, so recordings stay private [01:24]
- Balanced models are usually faster than real time [01:58]
- Always proofread names and technical terms [02:10]
- Clean text can be summarized, translated and reused [02:35]`;
  const POSTS = { caption: `Ever wondered how a computer "listens"? 🎧\n\nIt turns your voice into numbers, then a neural network that has heard thousands of hours of speech guesses the words. The best part: it can run entirely on your own PC, so your recordings never leave it.\n\nTry it on your next interview or meeting. 👇\n\n#speechtotext #privacy #productivity` };
  const ASK = ['It takes about **three or four minutes** for a ten minute video on a normal laptop with a balanced model [01:58].', 'Pricing is not mentioned directly. The closest part is the trade-off between speed and accuracy [01:47], where a balanced model is recommended.', 'The main advice is to **proofread names and technical terms** after transcribing [02:10], and to keep the audio playing while you edit so the timestamps stay in sync [02:22].'];

  const svgThumb = (a, b, glyph) => 'data:image/svg+xml;utf8,' + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 180"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs><rect width="320" height="180" fill="url(#g)"/><g fill="#fff" fill-opacity=".9">${glyph}</g></svg>`);
  const BARS = '<rect x="118" y="70" width="12" height="40" rx="6"/><rect x="138" y="52" width="12" height="76" rx="6"/><rect x="158" y="62" width="12" height="56" rx="6"/><rect x="178" y="46" width="12" height="88" rx="6"/><rect x="198" y="68" width="12" height="44" rx="6"/>';
  const PLAY = '<path d="M130 56l64 34-64 34z"/>';
  const GRID = '<rect x="96" y="56" width="128" height="68" rx="10" fill-opacity=".25"/><circle cx="130" cy="90" r="14"/><rect x="156" y="78" width="54" height="8" rx="4"/><rect x="156" y="94" width="38" height="8" rx="4"/>';
  const LOAF = '<ellipse cx="160" cy="98" rx="62" ry="36"/><path d="M122 86q14-12 28 0M150 80q14-12 28 0M178 86q14-12 28 0" stroke="#b45309" stroke-width="5" fill="none" stroke-linecap="round"/>';

  const D = {
    settings: null, jobs: [], seq: 0, items: [], dl: { state: 'idle', quality: '', pct: 0, message: '' }, upd: null, task: { state: 'idle', done: 0, total: 0 },
    models: [{ key: 'fast', name: 'Fast', mb: 145, ready: false, path: '' }, { key: 'balanced', name: 'Balanced', mb: 484, ready: true, path: '' }, { key: 'best', name: 'Best', mb: 1620, ready: false, path: '' }, { key: 'nava', name: 'Persian (Nava)', mb: 1620, ready: false, path: '' }, { key: 'parakeet', name: 'European languages (Parakeet, beta)', mb: 671, ready: false, path: '' }],
    ai: [{ id: 'gemini', name: 'Google Gemini', model: 'gemini-flash-latest', base: 'https://generativelanguage.googleapis.com/v1beta/openai', has_key: true, enabled: true, key_url: 'https://aistudio.google.com/apikey', free: true, custom: false },
      { id: 'openrouter', name: 'OpenRouter', model: 'meta-llama/llama-3.3-70b-instruct:free', base: '', has_key: false, enabled: true, key_url: 'https://openrouter.ai/keys', free: true, custom: false },
      { id: 'mistral', name: 'Mistral', model: 'mistral-small-latest', base: '', has_key: false, enabled: true, key_url: 'https://console.mistral.ai/api-keys', free: true, custom: false },
      { id: 'github', name: 'GitHub Models', model: 'gpt-4o-mini', base: '', has_key: false, enabled: true, key_url: 'https://github.com/settings/tokens', free: true, custom: false },
      { id: 'openai', name: 'OpenAI', model: 'gpt-4o-mini', base: '', has_key: false, enabled: true, key_url: 'https://platform.openai.com/api-keys', free: false, custom: false },
      { id: 'custom', name: 'Custom (OpenAI-compatible)', model: '', base: '', has_key: false, enabled: true, key_url: '', free: false, custom: true },
      { id: 'ollama', name: 'Ollama (on this PC)', model: '', base: 'http://localhost:11434/v1', has_key: false, enabled: true, key_url: 'https://ollama.com/download', free: true, custom: false, local: true }],
    clip: '', audioUrl: null,
  };
  const SET = { persian_engine: 'nava', european_engine: 'parakeet', cpu_use: 'balanced', dictation_on: false, dictation_mode: 'toggle', run_in_background: false, start_with_windows: false, dictation_hotkey: 'ctrl+alt+space', dictation_quality: 'fast', dictation_ai: false, fa_polish: true, fa_digits: 'keep', sub_layout: 'standard', redact_kinds: ['email', 'phone', 'card'], redact_words: '', ui_language: 'en', theme: 'dark', output_dir: '', default_language: 'auto', quality: 'balanced', source: 'smart', keep_audio: true, audio_kbps: 96,
    extras: { summary: true, simple: false, points: false, chapters: true }, translate_to: '', reply_language: '', ai_order: [], ai_models: {}, ai_bases: {}, ai_disabled: [],
    proxy: '', cookies_browser: '', cookies_file: '', hf_endpoint: '', vocab: '', watch_on: false, watch_folder: '', alert_done: true, auto_update_engines: true, extra_update_urls: [], clipboard_watch: true, recent_languages: ['en', 'es'],
    welcome_done: !Q.has('first'), window: {}, font_size: 15, show_timestamps: true, intro_anim: true,
    device: 'auto', word_timing: true, clean_audio: false, detect_speakers_default: 0, speaker_prefix: 'Speaker', record_device: '' };
  if (Q.get('lang')) SET.ui_language = Q.get('lang');
  if (Q.get('theme')) SET.theme = Q.get('theme');
  D.settings = SET;

  function mkItems() {
    const full = EN.map((s) => mk(...s));
    const big = { id: 'demo-1', title: 'How computers turn speech into text (in plain English)', uploader: 'Zimo Scribe Demo Channel', url: 'https://www.youtube.com/watch?v=demo', platform: 'youtube', duration: 192, language: 'en', method: 'whisper',
      created: '2026-11-09T18:20:00', updated: '2026-11-09T18:30:00', thumb_url: svgThumb('#7c3aed', '#22d3ee', BARS), has_audio: true, words: EN.reduce((a, x) => a + x[2].split(' ').length, 0), extras: ['summary', 'simple', 'points', 'chapters', 'posts', 'translation'],
      segments: full, speakers: {}, ai: { summary: SUMMARY, simple: SIMPLE, points: POINTS, chapters: CHAPTERS, posts: { ...POSTS }, translations: { es: ES.map((x, i) => mk(EN[i][0], EN[i][1], x)) }, chat: [] } };
    const small = (id, title, up, url, plat, dur, lang, method, a, b, glyph, created, words, text, extras, ai) => ({ id, title, uploader: up, url, platform: plat, duration: dur, language: lang, method, created, updated: created, thumb_url: svgThumb(a, b, glyph),
      has_audio: false, words, extras, segments: text.map((x, i) => mk(i * 12, i * 12 + 12, x)), speakers: {}, ai: { posts: {}, translations: {}, chat: [], ...ai } });
    return [big,
      small('demo-2', 'Building a calm morning routine: what actually works', 'The Slow Mind Podcast', 'https://www.youtube.com/watch?v=calm', 'youtube', 2412, 'en', 'captions', '#0ea5e9', '#6366f1', PLAY, '2026-11-08T07:05:00', 5230, ['Welcome to episode forty two.', 'Today we talk about mornings and why most routines fail.', 'The first rule is to keep it small.'], ['summary'], { summary: '**TL;DR:** Keep the routine tiny, anchor it to something you already do, and protect the first 30 minutes.' }),
      small('demo-3', 'Team meeting 2026-11-05.mp4', '', '', 'file', 1830, 'en', 'whisper', '#f43f5e', '#f59e0b', GRID, '2026-11-05T10:12:00', 3980, ['Okay, let us get started.', 'First item: the release date for the new version.', 'We agreed to ship on the twelfth, pending the final tests.'], ['summary', 'points'], { summary: '**Decisions:** release on the 12th, tests due Monday.', points: '- Ship on the 12th\n- Final tests due Monday' }),
      small('demo-4', 'Sourdough at home in 5 simple steps', 'Baker Lina', 'https://www.tiktok.com/@baker/video/1', 'tiktok', 74, 'en', 'whisper', '#f59e0b', '#ef4444', LOAF, '2026-11-02T16:40:00', 160, ['Step one, feed your starter the night before.', 'Step two, mix flour, water and salt.'], [], {}),
      { id: 'demo-5', title: 'Cómo funciona el texto a voz (video de ejemplo)', uploader: 'Canal de ejemplo', url: 'https://www.youtube.com/watch?v=fa', platform: 'youtube', duration: 31, language: 'es', method: 'whisper', created: '2026-10-30T12:00:00', updated: '2026-10-30T12:00:00', thumb_url: svgThumb('#10b981', '#0ea5e9', BARS), has_audio: false, words: 58, extras: [], segments: FA.map((s) => mk(...s)), speakers: {}, ai: { posts: {}, translations: {}, chat: [] } }];
  }
  D.items = Q.has('empty') ? [] : mkItems();

  const UPD_BASE = () => ({ configured: true, last_check: now(), last_ok: now(), error: '', current: { shell: '1.0.0', app: '1.0.0', 'yt-dlp': '2026.10.28' }, available: false, components: [], installer: null, required: false, locked: false, grace_days: 0, days_left: null,
    deadline: null, reminder_due: false, release: null, restart_pending: false, needs_installer: false, notice: null, has_manifest: true });
  const REL = { version: '1.0.1', title: 'Fixes downloads after YouTube changed its player', why: 'YouTube changed how it serves video this week. Older versions can no longer fetch audio reliably, so this update brings the fix. Your files, editor and library are not affected.',
    notes: [{ title: 'Downloads work again', text: 'Updated engine for YouTube, Instagram and TikTok.' }, { title: 'Faster start-up', text: 'The app opens about a second quicker.' }, { title: 'Small polish', text: 'Clearer messages when a site asks you to sign in.' }] };
  function setUpd(kind) {
    const u = UPD_BASE();
    if (kind === 'available') Object.assign(u, { available: true, components: [{ name: 'yt-dlp', kind: 'engine', from: '2026.10.28', to: '2026.11.09', size: 3200000, needs_installer: false }], release: { ...REL, title: 'A new download engine is ready', why: 'A fresh engine keeps downloads working. It installs silently and needs no restart.' } });
    if (kind === 'required' || kind === 'locked') Object.assign(u, { available: true, required: true, grace_days: 10, days_left: kind === 'locked' ? 0 : 7, locked: kind === 'locked', reminder_due: kind === 'required', deadline: now() + 7 * 86400,
      components: [{ name: 'app', kind: 'app', from: '1.0.0', to: '1.0.1', size: 6400000, needs_installer: false }, { name: 'yt-dlp', kind: 'engine', from: '2026.10.28', to: '2026.11.09', size: 3200000, needs_installer: false }], release: REL });
    D.upd = u;
  }
  setUpd(Q.get('upd') || 'none');

  /* ---- simulated jobs ---- */
  function platOf(u) { return /youtu/.test(u) ? 'youtube' : /instagram/.test(u) ? 'instagram' : /tiktok/.test(u) ? 'tiktok' : /(x|twitter)\.com/.test(u) ? 'x' : 'other'; }
  function newJob(kind, source, title, opts) {
    const id = 'dj' + (++D.seq);
    const steps = [{ id: 'fetch', state: 'pending', pct: 0 }, { id: 'transcript', state: 'pending', pct: 0 }];
    if (Object.values(opts.extras || {}).some(Boolean)) steps.push({ id: 'ai', state: 'pending', pct: 0 });
    if (opts.keep_audio !== false) steps.push({ id: 'audio', state: 'pending', pct: 0 });
    const j = { id, kind, source, title, state: 'queued', steps, pct: 0, phase: 'queued', message: 'Waiting', detail: '', eta: null, duration: null, engine: '', error: null, item_id: null, thumb: '', thumb_url: '', ready: false, warnings: [],
      options: opts, platform: kind === 'url' ? platOf(source) : 'file', _t0: now(), _sim: true, _bad: /error|bot/.test(source) };
    D.jobs.push(j); return j;
  }
  function simulate() {
    const t = now();
    D.jobs.filter((j) => j._sim && ['queued', 'running'].includes(j.state)).forEach((j) => {
      const first = D.jobs.filter((x) => ['queued', 'running'].includes(x.state))[0] === j; if (!first) return;
      const el = t - (j._t1 || (j._t1 = t)); const set = (sid, p) => j.steps.forEach((s, i) => { const k = j.steps.findIndex((x) => x.id === sid); if (i < k) { s.state = 'done'; s.pct = 100; } else if (i === k) { s.state = 'active'; s.pct = p; } });
      j.state = 'running'; j.duration = j.duration || 192; j.engine = 'Standard';
      if (j._bad && el > 1.8) { j.state = 'error'; j.phase = 'error'; j.message = 'YouTube wants to check you\'re human'; j.error = { code: 'yt_bot', title: "YouTube wants to check you're human", why: 'YouTube blocked the request.', fix: "In Settings > Network choose 'Use my browser sign-in'.", actions: ['settings:network', 'retry', 'details'], details: 'ERROR: Sign in to confirm you’re not a bot' }; return; }
      if (j.title === j.source) { j.title = 'How computers turn speech into text (in plain English)'; j.thumb_url = D.items[0] ? D.items[0].thumb_url : ''; }
      if (el < 1.5) { set('fetch', (el / 1.5) * 100); j.phase = 'contacting'; j.pct = Math.round(el * 4); }
      else if (el < 3) { set('transcript', 10); j.phase = 'captions'; j.detail = 'en'; j.pct = 10 + Math.round((el - 1.5) * 10); }
      else if (el < 9) { const f = (el - 3) / 6; set('transcript', f * 100); j.phase = 'transcribing'; j.detail = Math.round(f * 100) + '%'; j.preview = EN.slice(Math.max(0, Math.floor(f * EN.length) - 1), Math.floor(f * EN.length) + 1).map((x) => x[2]).join(' '); j.pct = 25 + Math.round(f * 45); j.eta = Math.round((1 - f) * 40); }
      else if (el < 11 && (j.preview = '', true) && j.steps.some((s) => s.id === 'ai')) { set('ai', ((el - 9) / 2) * 100); j.phase = 'summary'; j.pct = 75 + Math.round((el - 9) * 5); j.eta = null; }
      else if (el < 13 && j.steps.some((s) => s.id === 'audio')) { set('audio', ((el - 11) / 2) * 100); j.phase = 'saving_audio'; j.pct = 88 + Math.round((el - 11) * 5); }
      else { j.steps.forEach((s) => { s.state = 'done'; s.pct = 100; }); j.state = 'done'; j.pct = 100; j.phase = 'done'; j.message = 'Done'; j.ready = true; j.item_id = 'demo-1'; j.eta = null; }
    });
  }
  const view = (j) => { const o = { ...j }; delete o._t0; delete o._t1; delete o._sim; delete o._bad; delete o._frozen; return o; };
  const sceneJobs = Q.get('jobs');
  if (sceneJobs) {
    const mkSteps = (st) => st.map((s, i) => ({ id: ['fetch', 'transcript', 'ai', 'audio'][i], state: s[0], pct: s[1] }));
    const base = { kind: 'url', state: 'running', eta: 36, duration: 192, engine: 'Standard', error: null, item_id: null, thumb: '', thumb_url: D.items[0] ? D.items[0].thumb_url : '', ready: false, warnings: [], options: {}, platform: 'youtube', detail: '', message: '' };
    if (sceneJobs === 'running' || sceneJobs === 'mixed') D.jobs.push({ ...base, id: 'sj1', source: 'https://youtu.be/demo', title: 'How computers turn speech into text (in plain English)', steps: mkSteps([['done', 100], ['active', 48], ['pending', 0], ['pending', 0]]), pct: 41, phase: 'transcribing', detail: '48%' });
    if (sceneJobs === 'running' || sceneJobs === 'mixed') D.jobs.push({ ...base, id: 'sj2', source: 'https://youtu.be/two', title: 'Building a calm morning routine', thumb_url: D.items[1] ? D.items[1].thumb_url : '', state: 'queued', phase: 'queued', pct: 0, eta: null, steps: mkSteps([['pending', 0], ['pending', 0], ['pending', 0], ['pending', 0]]) });
    if (sceneJobs === 'error' || sceneJobs === 'mixed') D.jobs.push({ ...base, id: 'sj3', source: 'https://youtu.be/bot', title: 'https://youtu.be/bot', thumb_url: '', state: 'error', phase: 'error', pct: 12, eta: null, steps: mkSteps([['done', 100], ['pending', 0], ['pending', 0], ['pending', 0]]),
      error: { code: 'yt_bot', title: "YouTube wants to check you're human", why: 'YouTube blocked the request.', fix: '', actions: ['settings:network', 'retry', 'details'], details: 'ERROR: [youtube] bot: Sign in to confirm you’re not a bot' } });
    if (sceneJobs === 'mixed') D.jobs.push({ ...base, id: 'sj4', source: 'https://youtu.be/done', title: 'Sourdough at home in 5 simple steps', thumb_url: D.items[3] ? D.items[3].thumb_url : '', state: 'done', phase: 'done', pct: 100, eta: null, ready: true, item_id: 'demo-4', steps: mkSteps([['done', 100], ['done', 100], ['done', 100], ['done', 100]]),
      warnings: [{ code: 'ai_no_key', title: 'AI needs a free key', why: '', fix: '', actions: ['settings:ai'], task: 'summary' }] });
  }

  /* ---- audio (a soft generated tone so the player really plays) ---- */
  function audioUrl() {
    if (D.audioUrl) return D.audioUrl;
    const sr = 8000, secs = 192, n = sr * secs, buf = new ArrayBuffer(44 + n * 2), v = new DataView(buf);
    const w = (o, s) => { for (let i = 0; i < s.length; i++) v.setUint8(o + i, s.charCodeAt(i)); };
    w(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); w(8, 'WAVE'); w(12, 'fmt '); v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, sr, true); v.setUint32(28, sr * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); w(36, 'data'); v.setUint32(40, n * 2, true);
    for (let i = 0; i < n; i++) { const t = i / sr, env = 0.5 + 0.5 * Math.sin(t * 2.1), f = 180 + 60 * Math.sin(t * 0.7); v.setInt16(44 + i * 2, Math.sin(2 * Math.PI * f * t) * 900 * env, true); }
    D.audioUrl = URL.createObjectURL(new Blob([buf], { type: 'audio/wav' })); return D.audioUrl;
  }
  const viewItem = (it) => { const o = JSON.parse(JSON.stringify(it)); if (it.has_audio) o.audio_url = audioUrl(); o.voices = {}; Object.keys(it.voices || {}).forEach((k) => { o.voices[k] = audioUrl(); }); return o; };
  const lightItem = (it) => { const { segments, ai, speakers, ...r } = it; return { ...JSON.parse(JSON.stringify(r)), created: it.created, thumb: it.thumb_url ? 'x' : '' }; };
  const ERR = (code, title) => ({ ok: false, error: { code, title, why: '', fix: '', actions: [], details: '' } });

  window.DemoBackend = {
    _D: D, _setUpd: setUpd,
    async bootstrap() { return { version: '1.3.0', api_version: 1, background: true, shell: '1.0.0', platform: 'win32', frozen: false, settings: D.settings, out_dir: 'C:\\Users\\You\\Documents\\ZimoScribe', models: D.models, ai: D.ai, ai_kinds: ['caption', 'thread', 'blog', 'notes', 'quiz', 'script', 'minutes'], update: D.upd, first_run: !D.settings.welcome_done }; },
    async poll() {
      simulate();
      if (D.dl.state === 'running') { D.dl.pct = Math.min(100, D.dl.pct + 7); D.dl.message = Math.round(D.dl.pct * 4.84) + ' / 484 MB'; if (D.dl.pct >= 100) { D.dl.state = 'done'; D.models.forEach((m) => { if (m.key === D.dl.quality) m.ready = true; }); } }
      if (D.task.state === 'running') { D.task.done += 1; D.task.total = 8; if (D.task.done >= 8) { D.task = { state: 'done', done: 8, total: 8, result: { installed: ['app', 'yt-dlp'] } }; setUpd('none'); D.upd.restart_pending = true; D.upd.current.app = '1.0.1'; } }
      if (D.voice && D.voice.state === 'running') { D.voice.done += 1; if (D.voice.done >= D.voice.total) { D.voice.state = 'done'; const it = D.items.find((x) => x.id === D.voice.item_id); if (it) { it.voices = it.voices || {}; it.voices[D.voice.key] = 'demo'; } } }
      return { jobs: D.jobs.map(view), model_dl: { ...D.dl }, update: D.upd, update_task: { ...D.task }, voice_task: { ...(D.voice || { state: 'idle' }) }, dropped: [], busy: D.jobs.some((j) => ['queued', 'running'].includes(j.state)) };
    },
    async gpu_status() { return { cards: Q.has('gpu') ? 1 : 0, using: Q.has('gpu') }; },
    async dictation_state() { return { supported: true, enabled: !!SET.dictation_on, state: D.dict ? 'listening' : 'idle', hotkey: 'Ctrl+Alt+Space', hotkey_ok: true, error: '', last: '', seconds: 0 }; },
    async dictation_toggle() { D.dict = !D.dict; return { ok: true }; },
    async record_devices() { return { supported: !Q.has('norec'), devices: Q.has('nomic') ? [] : [{ id: 'mic1', name: 'Microphone (Realtek High Definition Audio)' }, { id: 'mix', name: 'Stereo Mix (Realtek High Definition Audio)' }, { id: 'usb', name: 'USB Podcast Microphone' }] }; },
    async record_start(dev) { D.rec = { t0: now(), dev }; return { ok: true, path: 'C:\\Users\\You\\Recording.mka' }; },
    async record_state() { const el = D.rec ? now() - D.rec.t0 : 0; return { recording: !!D.rec, seconds: Math.floor(el), level: D.rec ? -38 + Math.sin(el * 7) * 14 + Math.sin(el * 2.3) * 6 : -90, device: '', error: null, path: '' }; },
    async record_stop(send, o) { D.rec = null; if (send) { const j = newJob('file', 'C:\\Users\\You\\Recording 2026-11-21 09-30-00.mka', 'Recording 2026-11-21 09-30-00', o || {}); j.platform = 'file'; } return { ok: true, path: 'x' }; },
    async phone_start() { D.ph = { n: 0, t0: now() }; const rows = []; const side = 25; let d = ''; for (let y = 0; y < side - 4; y++) for (let x = 0; x < side - 4; x++) { const f = (x < 7 && y < 7) || (x > 13 && y < 7) || (x < 7 && y > 13); const ring = (a, b) => { const m = Math.max(Math.abs(a - 3), Math.abs(b - 3)); return m !== 2; }; let on; if (x < 7 && y < 7) on = ring(x, y); else if (x > 13 && y < 7) on = ring(x - 14, y); else if (x < 7 && y > 13) on = ring(x, y - 14); else on = ((x * 7 + y * 13 + x * y) % 5) < 2; if (on) d += `M${x + 2},${y + 2}h1v1h-1z`; } return { ok: true, url: 'http://192.168.1.23:50123/Zq3kP9xTb2mR', qr: d, side }; },
    async phone_state() { const el = D.ph ? now() - D.ph.t0 : 0; const c = D.ph ? (el > 3 ? 1 : 0) : 0; return { running: !!D.ph, url: '', active: 0, received: c ? [{ name: 'Voice note 14-32.m4a', size: 2400000 }] : [], count: c }; },
    async phone_stop() { D.ph = null; return { ok: true }; },
    async speakers_status() { return { engine: true, models: !Q.has('spkdl'), mb: 35 }; },
    async detect_speakers(id, n) { await sleep(900); const it = D.items.find((x) => x.id === id); const k = n || 2; const segs = it.segments.map((x, i) => ({ ...x, speaker: 'S' + (((i / 2) | 0) % k + 1) })); return { ok: true, segments: segs, speakers: Object.fromEntries(Array.from({ length: k }, (_, i) => ['S' + (i + 1), 'Speaker ' + (i + 1)])), count: k }; },
    async settings_get() { return D.settings; },
    async settings_set(p) { Object.assign(D.settings, p); return { ok: true, settings: { ...D.settings }, out_dir: D.settings.output_dir || 'C:\\Users\\You\\Documents\\ZimoScribe' }; },
    async window_state() { return true; },
    async inspect_link(url) {
      if (/list=/.test(url)) return { ok: true, kind: 'playlist', title: 'Speech technology: a short series', items: ['Part 1: Sound and numbers', 'Part 2: Neural networks', 'Part 3: Running offline', 'Part 4: Editing', 'Part 5: Using the text'].map((x, i) => ({ url: 'https://youtu.be/p' + i, title: x, duration: 300 + i * 90 })) };
      return { ok: true, kind: 'video', title: 'Video' };
    },
    async enqueue_links(items, o) { if (D.upd.locked) return { ok: false, error: { code: 'update_required', title: 'Update needed to download' } }; return { ok: true, ids: items.map((i) => newJob('url', i.url, i.title || i.url, o || {}).id) }; },
    async enqueue_paths(paths, o) { return { ok: true, ids: paths.map((p) => { const j = newJob('file', p, p.split(/[\\/]/).pop(), o || {}); j.platform = 'file'; return j.id; }) }; },
    async job_cancel(id) { const j = D.jobs.find((x) => x.id === id); if (j) { j.state = 'cancelled'; j.phase = 'cancelled'; } return true; },
    async job_cancel_all() { D.jobs.forEach((j) => { if (['queued', 'running'].includes(j.state)) j.state = 'cancelled'; }); return true; },
    async job_retry(id) { const j = D.jobs.find((x) => x.id === id); if (!j) return { ok: false, error: { code: 'unknown', title: 'Gone' } }; if (D.upd.locked && j.kind === 'url') return { ok: false, error: { code: 'update_required', title: 'Update needed' } }; Object.assign(j, { state: 'queued', error: null, pct: 0, phase: 'queued', _t1: 0, _sim: true, _bad: false, source: j.source.replace(/bot|error/g, 'ok') }); return { ok: true }; },
    async job_remove(id) { D.jobs = D.jobs.filter((x) => x.id !== id); return true; },
    async jobs_clear_finished() { D.jobs = D.jobs.filter((j) => ['queued', 'running'].includes(j.state)); return true; },
    async clipboard_url() { return D.clip; }, async clipboard_text() { return D.clip; },
    async pick_files() { return ['C:\\Users\\You\\Videos\\interview-final.mp4']; }, async pick_folder() { return 'D:\\Transcripts'; }, async pick_media_folder() { return ['D:\\Interviews\\one.mp3', 'D:\\Interviews\\two.mp4']; }, async pick_cookies_file() { return 'C:\\Users\\You\\cookies.txt'; },
    async library_list(q, sort, starredOnly) {
      let l = D.items.map(lightItem); if (starredOnly) l = l.filter((x) => x.starred); q = (q || '').trim().toLowerCase();
      if (q) l = l.filter((it) => { const full = D.items.find((x) => x.id === it.id), text = full.segments.map((s) => s.text).join(' '), hit = text.toLowerCase().indexOf(q); if (hit >= 0) it.snippet = '...' + text.slice(Math.max(0, hit - 50), hit + q.length + 90) + '...'; return hit >= 0 || (it.title + ' ' + it.uploader).toLowerCase().includes(q); });
      l.sort(sort === 'title' ? (a, b) => a.title.localeCompare(b.title) : sort === 'duration' ? (a, b) => b.duration - a.duration : (a, b) => (a.created < b.created ? 1 : -1)); return l;
    },
    async library_get(id) { const it = D.items.find((x) => x.id === id); return it ? viewItem(it) : null; },
    async library_star(id, on) { const it = D.items.find((x) => x.id === id); if (it) it.starred = !!on; return !!it; },
    async library_export_zip(ids, fmt) { return { ok: true, path: 'C:\\Users\\You\\Documents\\ZimoScribe transcripts.zip', count: ids.length }; },
    async tidy_fillers(segs) { let n = 0; const out = segs.map((s) => ({ ...s, text: s.text.replace(/\b(um|uh|erm)\b,?\s*/gi, () => { n++; return ''; }).trim() })).filter((s) => s.text); return { ok: true, segments: out, removed: n }; },
    async library_rename(id, title) { const it = D.items.find((x) => x.id === id); if (it) it.title = title; return !!it; },
    async library_delete(id) { D.items = D.items.filter((x) => x.id !== id); return true; },
    async save_segments(id, segs, spk) { const it = D.items.find((x) => x.id === id); if (it) { it.segments = segs; it.speakers = spk; } return { ok: true, saved_at: now() }; },
    async export_file(id, fmt, o) {
      o = o || {}; D.lastExport = { fmt, o };
      return { ok: true, path: 'C:\\Users\\You\\Documents\\ZimoScribe\\transcript.' + fmt };
    }, async reveal_path() { return true; },
    async qr_svg(text) { const side = 25; let d = ''; for (let y = 0; y < side; y++) for (let x = 0; x < side; x++) if (((x * 7 + y * 13 + text.length) % 3 === 0) || (x < 7 && y < 7)) d += `M${x} ${y}h1v1h-1z`; return { d, side }; },
    async cleanup_export(id, segs, o) { D.lastCleanup = { n: (segs || []).length, o }; return { ok: true, path: 'C:\\Users\\You\\Documents\\ZimoScribe\\edited\\talk (cleaned).mp3', video: !!(o && o.video), saved_seconds: 42 }; },
    async burn_export(id, segs, path) { if (!path) return { ok: false, need_video: true }; D.lastBurn = path; return { ok: true, path: 'C:\\Users\\You\\Documents\\ZimoScribe\\edited\\talk (captions).mp4' }; },
    async pick_video_file() { return 'C:\\Users\\You\\Videos\\talk.mp4'; },
    async clip_export(id, a, b) { D.lastClip = [a, b]; return { ok: true, path: 'C:\\Users\\You\\Documents\\ZimoScribe\\clips\\clip.mp3' }; },
    async pick_subtitle_file() { return 'C:\\Users\\You\\Downloads\\talk.srt'; },
    async import_subtitles(path) { const id = 'imp-' + (++D.seq); const segs = [mk(0, 3, 'Imported line one.'), mk(3, 6, 'Imported line two.')]; D.items.unshift({ id, title: 'talk', created: new Date().toISOString(), duration: 6, words: 6, language: 'en', platform: 'file', method: 'imported subtitles', starred: false, has_audio: false, segments: segs, speakers: {}, ai: { summary: '', simple: '', points: '', chapters: [], posts: {}, translations: {}, chat: [] }, url: '', thumb_url: '', voices: {} }); return { ok: true, id, title: 'talk', words: 6 }; },
    async ai_detect_local() { const p = D.ai.find((x) => x.id === 'ollama'); const found = Q.has('ollama'); if (found) { p.has_key = true; p.model = 'qwen3:8b'; } return { ok: true, found: [{ id: 'ollama', name: p.name, found, models: found ? ['qwen3:8b', 'llama3.2:3b'] : [], model: found ? 'qwen3:8b' : '' }], ai: D.ai }; },
    async text_for_copy(id) { const it = D.items.find((x) => x.id === id); return it ? it.segments.map((s) => s.text).join('\n') : ''; },
    async reveal() { return true; }, async open_output_folder() { return true; },
    async ai_state() { return D.ai; },
    async ai_save(pid, d) { const p = D.ai.find((x) => x.id === pid); if (p) { if (d.key) p.has_key = true; if ('model' in d) p.model = d.model; if ('base' in d) p.base = d.base; if ('enabled' in d) p.enabled = d.enabled; } return D.ai; },
    async ai_set_order(ids) { D.ai.sort((a, b) => ids.indexOf(a.id) - ids.indexOf(b.id)); return D.ai; },
    async ai_test(pid) { await sleep(600); const p = D.ai.find((x) => x.id === pid); return p && p.has_key ? { ok: true, message: 'ready' } : { ok: false, code: 'ai_auth', message: 'No key' }; },
    async ai_models() { await sleep(400); return ['gemini-flash-latest', 'gemini-2.5-flash', 'gemini-2.5-flash-lite', 'gemini-2.5-pro']; },
    async ai_run(id, task, o) {
      await sleep(task === 'translate' ? 1400 : 1000); const it = D.items.find((x) => x.id === id); if (!it) return ERR('file_missing', 'File not found');
      if (!D.ai.some((p) => p.has_key && p.enabled)) return { ok: false, error: { code: 'ai_no_key', title: 'AI needs a free key', why: '', fix: '', actions: ['settings:ai'], details: '' } };
      if (task === 'summary' || task === 'simple' || task === 'points') { const text = { summary: SUMMARY, simple: SIMPLE, points: POINTS }[task]; it.ai[task] = text; return { ok: true, text }; }
      if (task === 'chapters') { it.ai.chapters = CHAPTERS; return { ok: true, chapters: CHAPTERS }; }
      if (task === 'post') { const text = o.kind === 'caption' ? POSTS.caption : `**${o.kind[0].toUpperCase() + o.kind.slice(1)} draft**\n\nSpeech recognition turns sound into numbers and then into words. It can run entirely on your PC.\n\n- Keep it private\n- Proofread names\n- Reuse the text`; it.ai.posts[o.kind] = text; return { ok: true, text, kind: o.kind }; }
      if (task === 'translate') { const out = it.segments.map((s, i) => mk(s.start, s.end, o.lang === 'es' && ES[i] ? ES[i] : `(${o.lang}) ${s.text}`)); it.ai.translations[o.lang] = out; return { ok: true, segments: out, lang: o.lang }; }
      if (task === 'cleanup') return { ok: true, segments: it.segments.map((s) => ({ ...s, text: s.text.replace(/\bi\b/g, 'I').replace(/\s+/g, ' ').trim() })) };
      return ERR('unknown', 'Unknown');
    },
    async ai_ask(id, q, hist) { await sleep(1100); const text = ASK[(hist || []).length / 2 % ASK.length | 0]; return { ok: true, text }; },
    async voice_options() { return { voices: [['Kore', 'Clear and steady'], ['Charon', 'Calm and informative'], ['Puck', 'Upbeat'], ['Aoede', 'Light and breezy'], ['Zephyr', 'Bright'], ['Fenrir', 'Warm and lively']].map(([id, note]) => ({ id, note })), has_key: D.ai.some((p) => p.id === 'gemini' && p.has_key) }; },
    async voice_make(id, source, voice) { D.voice = { state: 'running', item_id: id, key: source.replace(':', '-') + '-' + voice, done: 0, total: 4, error: null }; return { ok: true, key: D.voice.key }; },
    async voice_cancel() { if (D.voice) D.voice.state = 'idle'; return true; },
    async voice_delete(id, key) { const it = D.items.find((x) => x.id === id); if (it && it.voices) delete it.voices[key]; return true; },
    async voice_export() { return { ok: true, path: 'C:\\Users\\You\\Documents\\ZimoScribe\\exports\\voice.mp3' }; },
    async ai_chat_clear(id) { const it = D.items.find((x) => x.id === id); if (it) it.ai.chat = []; return true; },
    async models_status() { return D.models; },
    async model_download(q) { D.dl = { state: 'running', quality: q, pct: 0, message: '' }; return true; },
    async model_cancel() { D.dl.state = 'idle'; return true; },
    async model_delete(q) { D.models.forEach((m) => { if (m.key === q) m.ready = false; }); return D.models; },
    async engine_refresh() { await sleep(900); return { ok: true, installed: false, message: 'already newest', from: '2026.10.26', to: '2026.10.26' }; },
    async update_check() { return D.upd; }, async update_ack() { D.upd.reminder_due = false; return true; },
    async update_apply() { D.task = { state: 'running', done: 0, total: 8 }; return true; },
    async update_install_file() { return { ok: true, installed: ['app'] }; }, async update_pick_file() { return 'C:\\Users\\You\\Downloads\\zimo-scribe-1.0.1.zimoscribeupdate'; },
    async restart_app() { return true; }, async quit_app() { return true; }, async open_url() { return true; }, async open_logs() { return true; },
    async diagnostics() { return 'Zimo Scribe 1.0.0 (shell 1.0.0)\nyt-dlp 2026.10.28 | python 3.12 | Windows-11\nmodels: fast=missing, balanced=ready, best=missing\nai: gemini=key\n\n(demo diagnostics)'; },
  };
})();
