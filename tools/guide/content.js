/* Text and figure definitions for docs/GUIDE.md. Edit here, then run: node tools/guide/build.js */
const sc = (hash, q = '', setup = null, extra = {}) => ({ hash, q, setup, ...extra });
const C = (sel, label, text, dir) => ({ sel, label, text, dir });
const click = (s) => async (p) => { await p.click(s); };
const nextStep = async (p) => { await p.click('#wzNext'); await p.waitForTimeout(350); };
const seq = (...fns) => async (p) => { for (const f of fns) await f(p); };
const wait = (ms) => async (p) => { await p.waitForTimeout(ms); };
const tall = { vp: [1280, 1000] };
const shortWin = { vp: [1280, 760] };

const sections = [];
const section = (id, title, intro, figures) => sections.push({ id, title, intro, figures });

/* ---------------------------------------------------------------- 1. first start */
section('first-start', '1. First start: the welcome tour',
  'The first time Zimo Scribe opens, a four-step tour asks only what it must. You can skip it at any time; everything can be changed later in **Settings**, and you can replay it from **Settings → About → Show the welcome tour**.', [
    { id: 'welcome-1', title: 'Step 1: what Zimo Scribe is', scene: sc('#/home', '&first=1&empty=1'), callouts: [
      C('.modal .wiz-steps', 'Progress dots', 'Four short steps. The filled dots show where you are.', 'b'),
      C('.modal .notes', 'Three promises', 'Paste a link and get the words; everything runs on your own computer; free, with no account.', 'l'),
      C('#wzSkip', 'Skip tour', 'Skips straight to the app. Nothing is lost; you can change every choice later.', 't'),
      C('#wzNext', 'Next', 'Goes to the next step.', 'tl')] },
    { id: 'welcome-2', title: 'Step 2: language and theme', scene: sc('#/home', '&first=1&empty=1', nextStep), callouts: [
      C('#wzLang', 'Interface language', 'Buttons and menus switch instantly. The app can still transcribe and translate about 100 languages whichever you pick.', 'r'),
      C('#wzTheme', 'Theme', '"Match my PC" follows Windows. Or force Light or Dark.', 'r'),
      C('#wzBack', 'Back', 'Returns to the previous step.', 't')] },
    { id: 'welcome-3', title: 'Step 3: choose a speech model', scene: sc('#/home', '&first=1&empty=1', seq(nextStep, nextStep)), callouts: [
      C('.qopts .qopt:nth-child(1)', 'Fast', 'Smallest download (145 MB). Good for clear audio and quick drafts.', 'l'),
      C('.qopts .qopt:nth-child(2)', 'Balanced (recommended)', '484 MB. Right for most videos, usually faster than real time on a normal laptop.', 'l'),
      C('.qopts .qopt:nth-child(3)', 'Best', '1.6 GB. For difficult audio, strong accents or background music.', 'l'),
      C('.modal .faint', 'It downloads once', 'The model downloads in the background. You can use the app (and captions-based transcripts) straight away.', 'b')] },
    { id: 'welcome-4', title: 'Step 4: optional AI key', scene: sc('#/home', '&first=1&empty=1', seq(nextStep, nextStep, nextStep)), callouts: [
      C('#wzGetKey', 'Get a free key', 'Opens Google\'s page where you create a free Gemini key in about a minute.', 'r'),
      C('#wzKey', 'Paste it here', 'The key is stored in the Windows credential store, not in a text file.', 'r'),
      C('#wzNoKey', 'Maybe later', 'Transcription never needs a key. Only summaries, translation, posts and chat do.', 't'),
      C('#wzNext', 'Start using Zimo Scribe', 'Saves the key (if you pasted one) and opens the home screen.', 'tl')] },
  ]);

/* ---------------------------------------------------------------- 2. home */
section('home', '2. The home screen: paste a link, get the words', 'Everything you do starts here. There is one big box and a few choices underneath it.', [
  { id: 'home-1', title: 'Start a transcript', scene: sc('#/home', '&empty=1'), callouts: [
    C('.rail .nav', 'Main sections', '**New** (this screen), **Library** (everything you made, with a counter) and **Settings**.', 'r'),
    C('.hero h1', 'Plain promise', 'Paste a link, get the words.', 'r'),
    C('#linkIn', 'The link box', 'Paste a YouTube, Instagram, TikTok or X link. Press Enter or the button to start. You can also just press Ctrl+V anywhere on this screen.', 'tl'),
    C('#pasteBtn', 'Paste', 'Takes the link from your clipboard in one click.', 'b'),
    C('#goBtn', 'Get transcript', 'Starts. With several links it says "Get 3 transcripts".', 'tl')] },
  { id: 'home-2', title: 'The choices under the box (1/2)', scene: sc('#/home', '&empty=1'), callouts: [
    C('#fileBtn', 'Open a file', 'Pick a video or audio file from your computer, or use Open a folder to queue every audio and video file inside one. You can also drop files anywhere in the window.', 'r'),
    C('#langBtn', 'Spoken language', '"Detect automatically" works for most videos. Pick a language if the video mixes several or starts with silence.', 'b'),
    C('.optbar .seg', 'Quality', 'Fast, Balanced or Best. Better is slower and uses more memory.', 'b'),
    C('.optbar .modelnote', 'Model status', 'Green means the speech model is on your PC. Otherwise it shows the one-time download size; click it to download now.', 'r')] },
  { id: 'home-2b', title: 'The choices under the box (2/2)', scene: sc('#/home', '&empty=1'), callouts: [
    C('.optbar .optgroup:nth-child(3)', 'AI extras', 'Tick what to create automatically: Summary, Simple words, Key points, Chapters. Needs a free AI key; without one the transcript is still made and a gentle note explains.', 'b'),
    C('#moreBtn', 'More options', 'Opens source, translation and audio choices (next picture).', 'b')] },
  { id: 'home-3', title: 'How it works and why you can trust it', scene: sc('#/home', '&empty=1', async (p) => { await p.evaluate(() => document.querySelector('#view-home').scrollTo?.(0, 9999)); await p.evaluate(() => document.querySelector('.how').scrollIntoView({ block: 'center' })); }), callouts: [
    C('.how .card:nth-child(1)', 'Step 1', 'Paste a link or drop a file.', 't'),
    C('.how .card:nth-child(2)', 'Step 2', 'Captions are instant. Otherwise Zimo Scribe listens on your PC; nothing is uploaded.', 't'),
    C('.how .card:nth-child(3)', 'Step 3', 'Read, edit, export or reuse the text.', 't'),
    C('.trust', 'Trust badges', 'Private, works offline, no account, free.', 'b')] },
  { id: 'home-more', title: 'More options', scene: sc('#/home', '&empty=1', click('#moreBtn')), callouts: [
    C('.srcopts .srcopt:nth-child(1)', 'Smart (default)', 'Uses the creator\'s captions when they exist (seconds), otherwise listens itself.', 'l'),
    C('.srcopts .srcopt:nth-child(2)', 'Captions first', 'Also accepts YouTube\'s automatic captions. Fastest, slightly less exact.', 'l'),
    C('.srcopts .srcopt:nth-child(3)', 'Always listen', 'Ignores captions and transcribes the audio locally. Slowest, most accurate.', 'l'),
    C('#trBtn', 'Translate into', 'Also creates a translation (needs an AI key). The original is never changed.', 'b'),
    C('#rlBtn', 'AI writes in', 'The language for summaries, chat and posts. "Same as the video" by default.', 'b'),
    C('label:has(#kaSw)', 'Keep the audio', 'Saves an MP3 so you can listen while editing.', 'b'),
    C('label:has(#ccSw)', 'Clean the audio first', 'Removes hum and noise and evens out the volume before listening. Helps with noisy or quiet recordings.', 'b'),
    C('#spkSeg', 'Who is speaking', 'Off, Auto, or a number of people. Labels every line with the voice that says it, using only your PC.', 't')] },
  { id: 'home-record', title: 'Record with a microphone', scene: sc('#/home', '&empty=1', async (p) => { await p.click('#recBtn'); await p.waitForSelector('#recGo'); }), callouts: [
    C('#recDev', 'Choose the input', 'Any microphone Windows knows. "Stereo Mix", if your sound card offers it, records what the PC itself is playing.', 'b'),
    C('#recGo', 'Record button', 'One click starts; the same button stops. The file is saved safely while you record.', 'r'),
    C('.rec-tip summary', 'Record what the PC plays', 'How to switch on Stereo Mix in Windows when it is hidden.', 't')] },
  { id: 'home-recording', title: 'While recording', scene: sc('#/home', '&empty=1', async (p) => { await p.click('#recBtn'); await p.waitForSelector('#recGo'); await p.click('#recGo'); await p.waitForTimeout(2200); }), callouts: [
    C('#recTime', 'Timer', 'How long you have been recording (up to six hours).', 'b'),
    C('#recLvl', 'Level meter', 'Moves with your voice. If it stays flat, the wrong input is selected or it is muted.', 'b'),
    C('#recStop', 'Stop and transcribe', 'Finishes the file and puts it into the queue with your current choices.', 't'),
    C('#recDiscard', 'Discard', 'Throws the recording away.', 'tl')] },
  { id: 'home-phone', title: 'Send from your phone', scene: sc('#/home', '&empty=1', async (p) => { await p.click('#phoneBtn'); await p.waitForSelector('.ph-qr svg'); await p.waitForTimeout(4200); }), callouts: [
    C('.ph-qr', 'Scan this', 'Your phone camera reads it and opens a private page served by this PC, over your own Wi-Fi.', 'r'),
    C('.ph-steps', 'Three steps', 'Same Wi-Fi, scan, then record a voice note or pick a video.', 'b'),
    C('#phGot', 'Received files', 'Each file appears here and goes straight into the queue. Nothing leaves your home network.', 't')] },
  { id: 'home-lang', title: 'Choosing a language', scene: sc('#/home', '&empty=1', click('#langBtn')), callouts: [
    C('.menu input', 'Search', 'Type part of the name in English or in the language itself.', 'r'),
    C('.menu', 'Recent and all languages', 'Languages you used lately come first, then everything alphabetically.', 'r')] },
  { id: 'home-multi', title: 'Several links at once', scene: sc('#/home', '&empty=1', async (p) => {
    await p.focus('#linkIn');
    await p.evaluate(() => { const i = document.querySelector('#linkIn'); const dt = new DataTransfer(); dt.setData('text', 'https://www.youtube.com/watch?v=intro01 https://youtu.be/lesson02\nhttps://www.tiktok.com/@baker/video/1'); i.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); });
  }), callouts: [
    C('.drafts', 'Waiting links', 'Paste a whole list (one per line or separated by spaces). Each link becomes a chip; click the × to remove one.', 'b'),
    C('#goBtn', 'One click', 'The button now says "Get 3 transcripts" and they run one after another.', 'tl')] },
  { id: 'home-clip', title: 'Clipboard detection', scene: sc('#/home', '&empty=1', async (p) => { await p.evaluate(() => { window.DemoBackend._D.clip = 'https://www.youtube.com/watch?v=Zk3dQ9a1pQw'; checkClipboard(); }); }), callouts: [
    C('#clipBanner .banner', 'Video link on your clipboard', 'When you come back to Zimo Scribe with a video link copied, it offers to use it. The link never leaves your PC. Turn this off in Settings → General.', 'b'),
    C('#clipUse', 'Use it', 'Puts the link in the box.', 't')] },
  { id: 'home-playlist', title: 'Playlists', scene: sc('#/home', '&empty=1', async (p) => { await p.fill('#linkIn', 'https://www.youtube.com/watch?v=abc&list=PLspeech'); await p.click('#goBtn'); await p.waitForSelector('.modal'); }), callouts: [
    C('#plOne', 'Only this video', 'A link inside a playlist can mean one video or the whole list. This takes just the one.', 'l'),
    C('#plAll', 'Select all / none', 'Quickly tick or untick the whole playlist.', 'b'),
    C('.modal [data-pi] >> nth=0', 'Pick videos', 'Untick the ones you do not want.', 'r'),
    C('#plGo', 'Add to the queue', 'The button shows how many are selected.', 'tl')] },
  { id: 'home-drop', title: 'Drag and drop', scene: sc('#/home', '&empty=1', async (p) => { await p.evaluate(() => { const dt = new DataTransfer(); dt.items.add(new File(['x'], 'interview.mp4')); window.dispatchEvent(new DragEvent('dragenter', { dataTransfer: dt, bubbles: true, cancelable: true })); }); }), callouts: [
    C('#drop .dropzone', 'Drop anywhere', 'Drag a video, an audio file or a link from your browser over the window. It works on every screen.', 'b')] },
]);

/* ---------------------------------------------------------------- 3. queue */
section('queue', '3. While it works: the queue', 'Each link or file becomes a card. They run one at a time, in order.', [
  { id: 'queue-running', title: 'A job in progress', scene: sc('#/home', '&jobs=running'), callouts: [
    C('.job.running .job-title', 'What it is', 'The video title and thumbnail appear as soon as the site answers.', 'r'),
    C('.job.running .steps', 'Steps', 'Find → Transcribe → AI extras → Audio. Finished steps turn green, the current one fills up.', 'b'),
    C('.job.running .progress', 'Progress', 'A real percentage once the listening starts, with a time estimate.', 'b'),
    C('.job.running .job-msg', 'Plain-language status', '"Listening and writing… 48%", "Reading the captions…", "Downloading the speech model (one time only)…".', 'b'),
    C('.job.running [data-jact="cancel"]', 'Cancel', 'Stops this job and cleans up its temporary files.', 'l'),
    C('.job.queued', 'Waiting its turn', 'Queued jobs wait in order. Cancel works on them too.', 'b')] },
  { id: 'queue-error', title: 'When something goes wrong', scene: sc('#/home', '&jobs=error'), callouts: [
    C('.errbox', 'A clear message, never a stack trace', 'Says what happened, why, and what to try. Here YouTube asked to confirm the visitor is human, which happens on shared networks and VPNs.', 'b'),
    C('.errbox [data-eact="settings:network"]', 'The fix is one click away', 'Opens exactly the setting that helps (here: use your browser\'s sign-in).', 't'),
    C('.job.error [data-jact="retry"]', 'Try again', 'Runs the same job again.', 'b'),
    C('.job.error [data-jact="remove"]', 'Remove', 'Dismisses the card.', 'b'),
    C('.errbox [data-eact="details"]', 'Copy details', 'Copies the technical text so you can send it to support.', 'l')] },
  { id: 'queue-done', title: 'Finished jobs', scene: sc('#/home', '&jobs=mixed'), callouts: [
    C('.job.done [data-jact="open"]', 'Open', 'Opens the finished transcript.', 'l'),
    C('.job.done .warnbox', 'Gentle warnings', 'The transcript is ready; only the optional AI part could not run (here: no AI key yet), with a button to fix it.', 'b'),
    C('#clearFin', 'Clear finished', 'Removes finished and failed cards from the queue. Transcripts stay in the library.', 'b'),
    C('#view-home .recent-grid', 'Recent', 'Your latest transcripts, one click away.', 't')] },
]);

/* ---------------------------------------------------------------- 4. workspace */
section('workspace', '4. The workspace: read, listen, edit', 'Open any transcript to get the workspace: the text on the left, the assistant on the right, the audio player underneath.', [
  { id: 'ws-1', title: 'The header', scene: sc('#/item/demo-1'), callouts: [
    C('#wsBack', 'Back', 'Returns to the library.', 'b'),
    C('#wsTitle', 'Title', 'Click the title to rename it. Press Enter to save.', 'b'),
    C('.ws-meta', 'Facts', 'Where it came from (click to open the page), channel, length, language, how it was made (from captions or transcribed here) and the word count.', 'b'),
    C('#wsCopy', 'Copy', 'Copy the text, with or without timestamps, or the summary.', 'b'),
    C('#wsExport', 'Export', 'Save as Word, plain text, Markdown, SRT, VTT or JSON.', 'b'),
    C('#wsMore', 'More', 'Show in folder, open the original page, delete.', 'l')] },
  { id: 'ws-2', title: 'The editing toolbar (1/2)', scene: sc('#/item/demo-1'), callouts: [
    C('#wsUndo', 'Undo / Redo', 'Ctrl+Z and Ctrl+Y: text edits, splits, joins, speaker changes and replace-all can all be undone.', 'tl'),
    C('#wsFindBtn', 'Find', 'Search the transcript and replace words (Ctrl+F).', 't'),
    C('#wsSpk', 'Speakers', 'Show a name tag on each line to mark who is talking.', 't'),
    C('#wsClean', 'Tidy up with AI', 'Fixes punctuation and obvious slips. Your words and timestamps stay, and it can be undone.', 'tr')] },
  { id: 'ws-2b', title: 'The editing toolbar (2/2)', scene: sc('#/item/demo-1'), callouts: [
    C('#wsLang', 'Original / translations', 'Appears once you have a translation. Switch the whole text to it.', 'b'),
    C('#wsFsDn', 'Text size', 'Make the text smaller or larger.', 'b'),
    C('#wsTs', 'Timestamps', 'Show or hide the times next to each line (this also affects exports).', 'b'),
    C('#wsFollow', 'Follow the audio', 'When on, the text scrolls to keep up with the player.', 'tr'),
    C('#wsState', 'Saved', 'Every change is saved automatically a moment after you stop typing.', 'b')] },
  { id: 'ws-3', title: 'Lines and player', scene: sc('#/item/demo-1'), callouts: [
    C('.srow[data-i="2"] .ts', 'Timestamp', 'Click it to play from exactly this line.', 'r'),
    C('.srow[data-i="2"] .txt', 'The text', 'Click and type to fix a word. Enter splits a line at the cursor; Backspace at the start of a line joins it to the one before.', 'r'),
    C('#pPlay', 'Play / pause', 'Ctrl+Space works from anywhere in the transcript.', 't'),
    C('#pBack', '10 seconds back / forward', 'Or Ctrl+[ and Ctrl+] for 5 seconds.', 't'),
    C('#pScrub', 'Seek bar', 'The little ticks are the chapters.', 't'),
    C('#pRate', 'Speed', '0.75× to 2×.', 't')] },
  { id: 'ws-playing', title: 'The text follows the audio', scene: sc('#/item/demo-1', '', async (p) => { await p.click('.srow[data-i="4"] .ts'); await p.waitForTimeout(1600); await p.click('#pPlay'); }), callouts: [
    C('.srow.active', 'The line being spoken', 'Highlighted and kept in view while the audio plays.', 'r'),
    C('#pCur', 'Current time', 'Matches the timestamps in the text.', 't'),
    C('#wsFollow', 'Follow', 'Switch off if you prefer to scroll by yourself.', 'b')] },
  { id: 'ws-find', title: 'Find and replace', scene: sc('#/item/demo-1', '', async (p) => { await p.keyboard.press('Control+f'); await p.fill('#fq', 'model'); await p.fill('#fr', 'engine'); }), callouts: [
    C('#fq', 'Find', 'Matches light up in the text; the current one is brighter.', 'b'),
    C('#fcount', 'Count', '"3 of 7". Enter jumps to the next match, Shift+Enter to the previous.', 'b'),
    C('#fcs', 'Match case', 'Off by default.', 'b'),
    C('#fr', 'Replace with', 'Type the new word.', 'b'),
    C('#frall', 'Replace all', 'Changes every match in one go. Undo brings them back.', 'b'),
    C('#fclose', 'Close', 'Or press Esc.', 'b')] },
  { id: 'ws-detect', title: 'Find who is speaking', scene: sc('#/item/demo-1', '', async (p) => { await p.click('#wsSpk'); await p.waitForSelector('.menu'); await p.locator('.menu button', { hasText: 'Find speakers' }).click(); await p.waitForSelector('#dsSeg'); await p.click('#dsSeg [data-n="2"]'); }), callouts: [
    C('#dsSeg', 'How many people?', 'Leave it on Auto, or tell Zimo Scribe how many people talk. That is usually more accurate.', 'b'),
    C('.modal-foot .btn.primary', 'Find speakers', 'Listens to the voices on your PC (the first time it downloads a small 35 MB voice model). One click on Undo brings the old labels back.', 't')] },
  { id: 'ws-review', title: 'Review the words the model was unsure about', scene: sc('#/item/demo-1', '', async (p) => { await p.keyboard.press('F8'); await p.waitForTimeout(700); }), callouts: [
    C('#wsReview', 'Unsure words', 'Shows how many words the speech model was not sure about. Click it, or press F8, to jump to the next one.', 'b'),
    C('.srow[data-i="0"] .txt', 'Wavy underline', 'Unsure words are underlined. Fix them and the mark disappears.', 'r')] },
  { id: 'ws-speakers', title: 'Speaker labels', scene: sc('#/item/demo-1', '', async (p) => { await p.click('#wsSpk'); await p.waitForSelector('.menu'); await p.locator('.menu button').first().click(); await p.waitForTimeout(150); await p.click('.srow[data-i="1"] .spk'); await p.waitForSelector('.menu'); }), callouts: [
    C('#wsSpk', 'Speakers on', 'Adds a name tag to each line.', 'b'),
    C('.srow[data-i="1"] .spk', 'Who is speaking?', 'Click a tag to pick a speaker for this line.', 'l'),
    C('.menu', 'Menu', 'Choose a speaker, add a new one, apply it to all following lines, rename speakers (the name changes everywhere), or clear the tag. Names appear in exports.', 'r')] },
  { id: 'ws-export', title: 'Export', scene: sc('#/item/demo-1', '', async (p) => { await p.click('#wsExport'); await p.waitForSelector('.menu'); }), callouts: [
    C('.menu button:has-text("Word")', 'Word document', 'A tidy .docx with headings and, if you like, timestamps. Right-to-left languages are set up correctly.', 'l'),
    C('.menu button:has-text("SRT")', 'Subtitles', 'SRT and VTT for video editors and players.', 'l'),
    C('.menu button:has-text("JSON")', 'Data', 'Everything, for developers.', 'l'),
    C('.menu button:has-text("Audio file")', 'Audio', 'Shows where the MP3 is saved.', 'l')] },
  { id: 'ws-clean', title: 'Tidy up with AI', scene: sc('#/item/demo-1', '', async (p) => { await p.click('#wsClean'); await p.waitForSelector('.modal'); }), callouts: [
    C('.modal p', 'What it does', 'Only punctuation and obvious mistakes are fixed. Words and timestamps are kept.', 'b'),
    C('.modal .btn.primary', 'Tidy up', 'Runs it. A toast offers **Undo** afterwards.', 'tl')] },
]);

/* ---------------------------------------------------------------- 5. assistant */
section('assistant', '5. The assistant panel', 'The right-hand side turns a transcript into useful things. Each tab shows a small dot once its result exists. On narrow windows the **Transcript / Assistant** switch at the top flips between the two sides.', [
  { id: 'as-summary', title: 'Summary', scene: sc('#/item/demo-1'), callouts: [
    C('#wsTabs', 'Tabs', 'Summary, Simple, Key points, Chapters, Translate, Create, Ask. Dots mean "already made".', 'b'),
    C('#wsPanel [data-seek] >> nth=0', 'Clickable times', 'Every time in a result is a button: click it to hear that moment.', 'l'),
    C('[data-copy="summary"]', 'Copy', 'Copies the formatted text.', 'b'),
    C('#wsPanel [data-run="summary"]', 'Redo', 'Writes it again if you want another take.', 'b')] },
  { id: 'as-generate', title: 'Not made yet? One click', scene: sc('#/item/demo-4'), callouts: [
    C('.gen', 'Explains what you get', 'Every tab says in one sentence what it will create.', 'r'),
    C('.gen .btn', 'Create', 'Makes it now. Needs a free AI key (Settings → AI); if it is missing, a clear message says so.', 't')] },
  { id: 'as-chapters', title: 'Chapters', scene: sc('#/item/demo-1', '', click('[data-tab="chapters"]')), callouts: [
    C('.chap >> nth=2', 'A chapter', 'Click to jump there. The chapter being played is highlighted.', 'r'),
    C('[data-copy="chapters"]', 'Copy as YouTube chapters', 'Copies "0:00 Intro" lines that you can paste into a video description.', 'b'),
    C('#pTicks', 'Ticks on the seek bar', 'The same chapters shown on the timeline. If the creator already added chapters, those are used, free.', 't')] },
  { id: 'as-translate', title: 'Translate', scene: sc('#/item/demo-1', '', click('[data-tab="translate"]')), callouts: [
    C('#trPick', 'Language', 'Any of ~100 languages. Recent ones are at the top.', 'b'),
    C('#trGo', 'Translate', 'Translates the whole transcript, line by line, keeping the timing.', 'b'),
    C('[data-view="es"]', 'Ready translations', 'Each finished translation is kept. "View" shows it in the transcript.', 'l')] },
  { id: 'as-translated', title: 'Reading the translation', scene: sc('#/item/demo-1', '', seq(click('[data-tab="translate"]'), click('[data-view="es"]'))), callouts: [
    C('#wsLang', 'Showing: Spanish', 'The transcript switches to the translation. Pick "Original" to go back.', 'b'),
    C('.srow.ro >> nth=0', 'Read-only', 'Translations are not edited by hand, so the original stays the single source of truth. Copy and Export follow the language you are viewing.', 'r')] },
  { id: 'as-listen-1', title: 'Listen: choose what to read and who reads it', scene: sc('#/item/demo-1', '', seq(click('[data-tab="translate"]'), click('[data-tab="listen"]'))), callouts: [
    C('#lsSrc', 'What to read', 'The original transcript, any translation you made, or the summary. A Spanish translation is read in natural Spanish.', 'b'),
    C('#lsVoice', 'Pick a voice', 'Six natural voices. Each one reads every language.', 'b'),
    C('#lsGo', 'Make audio', 'Creates an MP3 with a natural, human-sounding voice instead of a robotic one. Long texts are made in parts.', 'r')] },
  { id: 'as-listen-2', title: 'Listen: play, save or delete the audio', scene: sc('#/item/demo-1', '', seq(click('[data-tab="listen"]'), click('#lsGo'), async (p) => { await p.waitForSelector('.voicecard audio', { timeout: 8000 }); await p.evaluate(() => document.querySelector('.voicecard').scrollIntoView({ block: 'center' })); await p.waitForTimeout(300); })), callouts: [
    C('.voicecard audio', 'Play it here', 'Listen right away without leaving the app.', 't'),
    C('[data-vsave]', 'Save a copy', 'Puts an MP3 in the exports folder and shows it, ready to share or upload.', 'b'),
    C('[data-vdel]', 'Delete', 'Removes this audio. You can make another with a different voice.', 'l')] },
  { id: 'as-create', title: 'Create: turn it into something to post', scene: sc('#/item/demo-1', '', click('[data-tab="create"]')), callouts: [
    C('.kinds', 'Six formats', 'Social caption, thread, blog post, study notes, quiz, 60-second script.', 'b'),
    C('.kind.on', 'Done already', 'A tick shows which ones you have made.', 'r'),
    C('[data-copy="create"]', 'Copy', 'Paste it wherever you publish.', 'b')] },
  { id: 'as-ask-1', title: 'Ask this video', scene: sc('#/item/demo-1', '', click('[data-tab="ask"]')), callouts: [
    C('.suggest', 'Suggestions', 'Tap one to start.', 't'),
    C('#askIn', 'Your question', 'Ask anything about what was said.', 't')] },
  { id: 'as-ask-2', title: 'Answers with proof', scene: sc('#/item/demo-1', '', async (p) => { await p.click('[data-tab="ask"]'); await p.click('[data-sug] >> nth=0'); await p.waitForSelector('.msg.a:not(.typing)', { timeout: 6000 }); await p.waitForTimeout(300); }), callouts: [
    C('.msg.u', 'You', 'Your question.', 'l'),
    C('.msg.a', 'Answer', 'Based only on this transcript. Times in the answer are clickable so you can hear the source.', 'l'),
    C('#askClear', 'Clear chat', 'Starts fresh. The chat is saved with the transcript.', 'tl')] },
]);

/* ---------------------------------------------------------------- 6. library */
section('library', '6. The library', 'Everything you transcribe lives on your computer, in a folder you choose, and in this searchable list.', [
  { id: 'lib-1', title: 'Your transcripts', scene: sc('#/library'), callouts: [
    C('#libQ', 'Search', 'Searches titles **and everything that was said** inside every transcript.', 'l'),
    C('#libStar', 'Starred', 'Shows only the transcripts you starred. Star one with the star on its card.', 'l'),
    C('#libSort', 'Sort', 'Newest, title A–Z or longest.', 'l'),
    C('#zipAll', 'Export all', 'Saves every listed transcript into one ZIP file, in the format you pick (TXT, Word, HTML, CSV, SRT and more).', 'l'),
    C('#openFolder', 'Open folder', 'Opens the folder on your PC that holds all the files.', 'l'),
    C('.lcard >> nth=0', 'A transcript', 'Thumbnail, length, date, language, how it was made, word count and badges for what you have created.', 'l'),
    C('[data-lmenu] >> nth=0', 'More', 'Open, star, rename, show in folder, delete.', 'l')] },
  { id: 'lib-search', title: 'Search inside what was said', scene: sc('#/library', '', async (p) => { await p.fill('#libQ', 'neural'); await p.waitForTimeout(500); }), callouts: [
    C('.lsnip', 'The matching sentence', 'Search finds the words even if they are not in the title, and shows the sentence with the match highlighted.', 'r')] },
  { id: 'lib-menu', title: 'Card menu', scene: sc('#/library', '', async (p) => { await p.click('[data-lmenu] >> nth=0'); await p.waitForSelector('.menu'); }), callouts: [
    C('.menu', 'Actions', 'Delete asks for confirmation and removes the files from your computer.', 'r')] },
  { id: 'lib-empty', title: 'An empty library', scene: sc('#/library', '&empty=1'), callouts: [
    C('.empty .btn.primary', 'New transcript', 'Goes back to the home screen.', 't')] },
]);

/* ---------------------------------------------------------------- 7. settings */
section('settings', '7. Settings', 'Six sections. Changes are saved the moment you make them.', [
  { id: 'set-general', title: 'General', scene: sc('#/settings/general', '', null, tall), callouts: [
    C('.set-nav', 'Sections', 'General, Speech, AI, Network, Updates, About. A dot shows when an update is waiting.', 'r'),
    C('#uiLang', 'Language', 'Interface language.', 'l'),
    C('#themeSeg', 'Theme', 'Match my PC / Light / Dark.', 'l'),
    C('#fs', 'Text size', 'For the transcript editor.', 'l'),
    C('#swTs', 'Timestamps', 'Show them by default.', 'l'),
    C('#outPick', 'Where transcripts are saved', 'Change the folder. Existing ones stay where they are.', 'l'),
    C('#swClip', 'Clipboard links', 'Offer to use a copied video link.', 'l')] },
  { id: 'set-speech', title: 'Speech', scene: sc('#/settings/transcription', '', null, tall), callouts: [
    C('#defLang', 'Default language', 'Used when you start a new transcript.', 'l'),
    C('#srcSeg', 'Where the text comes from', 'Smart, captions first, or always listen.', 'l'),
    C('.modelrow >> nth=0', 'Models', 'Each model shows its size and whether it is on your PC. Download or delete them here.', 'r'),
    C('#hfe', 'Download address (mirror)', 'If the usual host is blocked where you live, paste a mirror address here and downloads go through it.', 't')] },
  { id: 'set-speech-dl', title: 'Downloading a model', scene: sc('#/settings/transcription', '', async (p) => { await p.click('[data-mdl="fast"]'); await p.waitForTimeout(2600); }, tall), callouts: [
    C('.modelrow .progress', 'Progress', 'A resumable download: if the connection drops it continues where it stopped.', 'b'),
    C('#mcancel', 'Cancel', 'Stops the download.', 'l')] },
  { id: 'set-dictation', title: 'Dictation anywhere', scene: sc('#/settings/dictation', '', null, tall), callouts: [
    C('label:has(#swDict)', 'Turn it on', 'Press the shortcut in any program, speak, press it again: the words are typed where your cursor is. Zimo Scribe must be open (it can be minimised).', 'b'),
    C('#dictKey', 'Shortcut', 'Click and press the keys you prefer.', 'l'),
    C('#dictQ', 'Accuracy', 'Fast is usually enough for short phrases.', 'b'),
    C('label:has(#swDictAi)', 'Tidy with AI', 'Adds punctuation and removes filler words with your own AI before typing.', 'l')] },
  { id: 'set-speed', title: 'Speed, accuracy and speakers', scene: sc('#/settings/transcription', '', async (p) => { await p.evaluate(() => document.querySelector('#devSeg').scrollIntoView({ block: 'center' })); await p.waitForTimeout(300); }, tall), callouts: [
    C('#devSeg', 'Graphics card', 'Automatic uses an NVIDIA card when the PC has one that works, and quietly falls back to the processor if it does not.', 'b'),
    C('#gpuNote', 'What was found', 'Tells you whether a usable card was detected.', 'r'),
    C('label:has(#swWords)', 'Time every word', 'Lets you jump to any word, follows the spoken word while playing, and cuts subtitles exactly.', 'b'),
    C('label:has(#swSpk)', 'Find speakers', 'Switch on to label voices in every new transcript.', 'b')] },
  { id: 'set-ai', title: 'AI', scene: sc('#/settings/ai', '', null, tall), callouts: [
    C('.banner', 'Status', 'Green when at least one provider has a key.', 'b'),
    C('#rLang', 'AI writes in', 'Which language summaries, chat and posts use.', 'l'),
    C('.prov[data-pid="gemini"] [data-getkey]', 'Get a free key', 'Opens the provider\'s key page.', 'b'),
    C('.prov[data-pid="gemini"] [data-key]', 'Your key', 'Stored in the Windows credential store. Shown only as dots.', 'b'),
    C('.prov[data-pid="gemini"] [data-list]', 'List models', 'Asks the provider which models you can use, so a retired model name never blocks you.', 'b'),
    C('.prov[data-pid="gemini"] [data-test]', 'Test', 'Checks the key with a tiny request.', 'b'),
    C('.prov[data-pid="gemini"] [data-mv="1"]', 'Order', 'Providers are tried top to bottom. If one runs out of free quota, the next takes over automatically.', 'l')] },
  { id: 'set-network', title: 'Network', scene: sc('#/settings/network', '', null, shortWin), callouts: [
    C('#proxy', 'Proxy', 'If your internet needs a proxy or VPN tool to reach video sites, enter its address (for example http://127.0.0.1:10809).', 'b'),
    C('#cb', 'Browser sign-in', 'Lets Zimo Scribe borrow the sign-in of a browser where you are logged in. Fixes "sign in to confirm you\'re not a bot", private posts and age checks. Firefox works best.', 'b'),
    C('#cfPick', 'Cookies file', 'Advanced alternative: a cookies.txt exported from your browser.', 'b'),
    C('.note', 'Privacy', 'The sign-in stays on this PC and is only used to fetch the video you asked for.', 't')] },
  { id: 'set-updates', title: 'Updates', scene: sc('#/settings/updates', '&upd=required', async (p) => { await p.keyboard.press('Escape'); await p.waitForTimeout(300); }, tall), callouts: [
    C('.banner', 'Status', 'Tells you plainly whether you are up to date, an update is ready, or one is required (with the days left).', 'b'),
    C('#updNow', 'Update now', 'Installs everything that is waiting.', 'l'),
    C('#updCheck', 'Check now', 'The app also checks by itself once a day.', 'l'),
    C('.kv', 'Versions', 'The app, the small launcher and the download engine.', 'r'),
    C('#swAuto', 'Auto-update the engine', 'Small silent fixes that keep video sites working.', 'l'),
    C('#updFile', 'Install from a file', 'Got a .zimoscribeupdate file (for example via Telegram)? Install it here without any internet access to the update server.', 'l'),
    C('#extraUrls', 'Extra addresses', 'Optional backup update addresses.', 't')] },
  { id: 'set-about', title: 'About', scene: sc('#/settings/about', '', null, tall), callouts: [
    C('.set-sec .card >> nth=1', 'Privacy in four lines', 'What stays on your PC and what (optionally) leaves it.', 'r'),
    C('.kv >> nth=0', 'Keyboard shortcuts', 'Press F1 anywhere to see them.', 'r'),
    C('#abDiag', 'Copy diagnostics', 'Versions and settings (never keys or transcripts) for a support request.', 'b'),
    C('#abLogs', 'Open logs folder', 'Log files for troubleshooting.', 'b'),
    C('#abWelcome', 'Welcome tour', 'Replays the first-run tour.', 'b')] },
]);

/* ---------------------------------------------------------------- 8. updates */
section('updates', '8. Updates from your own server', 'Zimo Scribe can be updated **after install, from the owner\'s own server**, whichever way people got the app (installer, portable zip or source code). A copy only ever accepts updates signed with the owner\'s key. If an update is *required*, every person gets **10 days, counted from the first time their own copy sees it**, and one friendly explanation per day.', [
  { id: 'upd-pill', title: 'A quiet hint', scene: sc('#/home', '&upd=available', async (p) => { }), callouts: [
    C('#upill', 'Update ready', 'Optional updates (like a new download engine) are just a small pill in the side bar. Click it to see what is new.', 'r')] },
  { id: 'upd-daily', title: 'The daily dialog: why, and how long', scene: sc('#/home', '&upd=required'), callouts: [
    C('.modal .countdown', 'Countdown', 'The 10 days start the first time **this** copy sees the update, so nobody is cut off all at once. Shown once per day.', 'b'),
    C('.modal .notes', 'Why and what is new', 'Written by you for every release: a short "why" and a few bullet points.', 'r'),
    C('#updGo', 'Update now', 'Downloads (resumable, checked against the signature) and installs.', 'tl'),
    C('.modal .btn.ghost', 'Remind me tomorrow', 'Closes the box until tomorrow.', 'tr'),
    C('#upill', 'Always available', 'The same dialog opens from the side bar any time.', 'r')] },
  { id: 'upd-progress', title: 'Installing', scene: sc('#/home', '&upd=required', async (p) => { await p.click('#updGo'); await p.waitForTimeout(1200); }), callouts: [
    C('#updProg .progress', 'Progress', 'Downloads each part, verifies its fingerprint, then installs.', 'b')] },
  { id: 'upd-restart', title: 'Restart to finish', scene: sc('#/home', '&upd=required', async (p) => { await p.click('#updGo'); await p.waitForFunction(() => /Restart/i.test(document.querySelector('.modal')?.innerText || ''), null, { timeout: 15000 }); }, { wait: 600 }), callouts: [
    C('.modal .btn.primary', 'Restart now', 'The app closes and opens again by itself. If the new version fails to start twice, the previous version is restored automatically.', 'tl'),
    C('.modal .btn.ghost', 'Later', 'Keeps working; a "Restart to finish" pill waits in the side bar.', 'tr')] },
  { id: 'upd-locked', title: 'After the 10 days', scene: sc('#/home', '&upd=locked'), callouts: [
    C('.modal .countdown.locked', 'Downloads paused', 'Only downloading from video sites is switched off. Transcribing your own files, the editor and the library all keep working.', 'b'),
    C('.modal .btn.ghost', 'Continue without downloading', 'Closes the box so you can keep working.', 'tr'),
    C('#updGo', 'Update now', 'Brings downloads back immediately.', 'tl')] },
  { id: 'upd-locked-home', title: 'The locked state on the home screen', scene: sc('#/home', '&upd=locked', async (p) => { await p.keyboard.press('Escape'); await p.waitForTimeout(300); }), callouts: [
    C('.banner.bad', 'Banner', 'A permanent but calm reminder with the update button.', 'b'),
    C('#fileBtn', 'Files still work', 'Everything that does not need a video site keeps working.', 'b'),
    C('#upill', 'Side-bar pill', 'Red while paused.', 'r')] },
]);

/* ---------------------------------------------------------------- 9. appearance */
section('appearance', '9. Light theme and small windows', 'The interface adapts to every window size and every language; nothing overlaps or gets cut off.', [
  { id: 'look-light', title: 'Light theme', scene: sc('#/home', '&theme=light&jobs=mixed'), callouts: [
    C('.rail', 'Same app, light colors', 'Choose Light, Dark or "Match my PC" in Settings → General.', 'r')] },
  { id: 'look-light-ws', title: 'Light theme: workspace', scene: sc('#/item/demo-1', '&theme=light'), callouts: [
    C('#wsRows', 'Comfortable reading', 'High contrast text; timestamps and badges keep their meaning in both themes.', 'r')] },
  { id: 'look-other-lang', title: 'A transcript in another language', scene: sc('#/item/demo-5', ''), callouts: [
    C('#wsRows', 'Text direction is automatic', 'Each line follows its own language. A Spanish transcript reads left-to-right and an Arabic or Hebrew one reads right-to-left, even inside an English interface.', 'l'),
    C('.ws-meta', 'Detected language', 'The language badge shows what was spoken, so you always know what you are reading.', 'b')] },
  { id: 'look-small', title: 'A small window', scene: sc('#/home', '&jobs=mixed', null, { vp: [800, 600] }), callouts: [
    C('.rail', 'Compact side bar', 'Below about 1060 px the side bar shrinks to icons.', 'r'),
    C('#linkbox', 'Everything reflows', 'Text wraps instead of being cut off.', 'b')] },
  { id: 'look-phone', title: 'A very narrow window', scene: sc('#/item/demo-1', '', null, { vp: [480, 800] }), callouts: [
    C('.ws-switch', 'Transcript / Assistant', 'In a narrow window the two sides become two pages you flip between.', 'b'),
    C('.rail', 'Navigation at the bottom', 'The side bar moves to the bottom edge.', 't')] },
  { id: 'look-shortcuts', title: 'Keyboard shortcuts (F1)', scene: sc('#/home', '', async (p) => { await p.keyboard.press('F1'); await p.waitForSelector('.modal'); }), callouts: [
    C('.modal .kv', 'All shortcuts', 'Press F1 at any time. Esc closes any box.', 'r')] },
]);

/* ---------------------------------------------------------------- render */
const HEAD = `# Zimo Scribe: Guide

*Paste a video link. Get the words.*

This guide has two parts:

* **Part A: A tour of every screen** (for anyone using the app). Each picture has numbered yellow badges; the list right under the picture explains what each badge points to.
* **Part B: Owner's handbook** (for you): how to put the project on GitHub, build the Windows app, test it, publish updates from your own server, and what to do when a video site changes.

> All pictures were taken from the real interface running on sample data.

---

# Part A. A tour of every screen
`;

const TAIL = `
---

# Part B. Owner's handbook

## B1. What is in the zip

| Path | What it is |
|---|---|
| \`app.py\`, \`zimo_boot.py\`, \`zimo_updater.py\`, \`zimo_update_config.py\` | The small, stable **launcher**. It is never replaced by an update. |
| \`zimo_scribe/\` | The application (Python). Delivered as an *app update* when it changes. |
| \`ui/\` | The interface (HTML/CSS/JS). Also part of the app update. |
| \`tools/release.py\` | Your **release tool**: makes keys, packs updates, signs and uploads them. |
| \`tools/healthcheck.py\` | Daily health check (server + sample links) with Telegram alerts. |
| \`server/README.md\` | How to host updates on your VPS (Cloudflare + Caddy). |
| \`zimo_scribe.spec\`, \`installer/\` | Recipes for the Windows program and installer. |
| \`.github/workflows/build-windows.yml\` | The automatic build on GitHub. |
| \`tests/\` | Automated tests (backend and browser). |

## B2. First test, step by step

**Do this once, in this order. Nothing is published to users until you do the last step yourself.**

### Step 1: Prepare your PC (one time)

* Install **Git** (you have Git Bash) and **Python 3.12** (python.org, tick "Add python.exe to PATH").
* Open Git Bash in the folder where you extracted the zip:

\`\`\`bash
cd zimo_scribe
pip install cryptography
\`\`\`

### Step 2: Create your update address and keys (one time)

First create the DNS record (see \`server/README.md\`, section 1), then:

\`\`\`bash
python tools/release.py init
\`\`\`

Type the address, for example \`https://updates.yourdomain.com/clipscript/\`. This creates your private signing keys in
\`C:\\Users\\YOU\\.zimo-scribe-keys\\\` and writes the address + **public** key into \`zimo_update_config.py\`.
**Copy that keys folder to a USB stick or password manager now.** If it is lost, installed apps can no longer accept your updates.
(You can postpone this and test the app first. Then the app simply says "Updates are not set up in this copy".)

### Step 3: Put the project on GitHub

Create an empty repository on github.com (private is fine), then:

\`\`\`bash
git init -b main
git add .
git commit -m "Zimo Scribe 1.0.0"
git remote add origin https://github.com/YOU/zimo-scribe.git
git push -u origin main
\`\`\`

### Step 4: Build and run the automatic tests (one button, one run)

The build no longer starts by itself when you push, so you never waste free minutes by accident.

1. GitHub → your repository → **Actions** → **Build Windows app** → **Run workflow**.
2. In the box *Optional: video links to test*, paste one or more real links (YouTube, Instagram, TikTok, X), separated by spaces. These are tested for real: the app checks each link and tries to make a full transcript.
3. Press the green **Run workflow** button. Wait 20-35 minutes.

What the run does, in order (every part is reported):

* Interface tests (every screen at 7 window sizes, light/dark, both languages, click-through of the main journeys)
* Unit tests (backend, update system, the end-to-end test code itself)
* Build the program, then **self-test** it (every bundled part loads)
* **Real end-to-end test of the built program:** downloads the speech model, turns a real speech recording into text, turns an MP4 **video** into text, exports TXT/SRT/VTT/Markdown/Word/JSON, tests the library (copy, rename, search by spoken words, edit and save), and the update check. Then it tries real YouTube, Instagram, TikTok and X links and your own links.
* **Starts the real window** on Windows, waits 30 seconds, checks it stays open and takes a **screenshot** of it
* If you added the secret: **real translations in 5 languages and a real natural voice**
* Builds the installer, **installs it silently, self-tests the installed copy, uninstalls it**
* Makes the portable zip

When it finishes, open the repository's main **Code** page and click **Releases** (right side). The newest private draft, named *Test build N*, holds these files:

* \`ZimoScribe-Setup-1.0.0.exe\`: the installer
* \`ZimoScribe-portable-1.0.0.zip\`: the same app without installing
* \`reports/e2e-report.txt\`: the result of every real test, with times and what a user would see for each site
* \`reports/window-screenshot.png\`: the real window on Windows
* \`reports/window-app.log\`, \`reports/installed-selftest.txt\`, \`selftest-report.txt\`

**Optional but recommended: a real test of translation and the natural voice.** Add your Gemini key as a private GitHub secret (never paste it in a chat or a file):
repository **Settings → Secrets and variables → Actions → New repository secret**, name \`GEMINI_API_KEY\`, value = your key. The run then also translates the test speech into Spanish, German, Arabic and French and makes a real Spanish voice, and saves \`reports/translation-samples.txt\` and \`reports/voice-sample-spanish.mp3\`. Read the translations and listen to the MP3: that is the honest check of "does it sound human, not robotic". Without the secret that line says SKIP.

Even if a check fails, the files and reports are still saved. The run turns red only to tell you something needs a look.
Video sites often block cloud computers ("confirm you are not a bot"); those site lines say INFO and never fail the build.
What matters for the first launch is that the **core** lines (model, transcription, video, exports, library) are OK.
Send me the text of \`e2e-report.txt\` and I will fix whatever it shows.

### Step 5: Test everything once

Install it and go through this list. Tick each line:

| # | Test | Expected |
|---|---|---|
| 1 | First start | Welcome tour appears; skip or finish it |
| 2 | Paste a **YouTube video with captions** (on your own PC and internet) | Text appears in seconds ("From captions") |
| 3 | Paste a YouTube video **without captions** | Model downloads once, then "Listening and writing…" |
| 4 | Paste an **Instagram reel**, a **TikTok**, an **X** video | Each works, or shows a clear message with a fix |
| 5 | Paste a **playlist** link | Playlist dialog; pick two |
| 6 | Open a **local video/audio file**, and drag one onto the window | Transcript made |
| 7 | Open a transcript | Click timestamps: audio jumps. Edit a word, wait: "Saved" |
| 8 | Find/replace, undo, split/join a line, speakers | As in section 4 |
| 9 | Export Word, SRT, VTT, Markdown | Files open correctly (also try right-to-left text in Word) |
| 10 | Settings → AI: paste a free Gemini key → Test | "Works". Then Summary, Chapters, Translate, Create, Ask |
| 11 | Drag the window to very small and very large | No cut-off text |
| 12 | Settings → General → Language → the other interface language | Everything is translated |
| 13 | Close and reopen | Library and settings are still there |
| 14 | Uninstall and install the **next** setup over it | Upgrades in place, keeps your data |

### Step 6: Test the update system (important)

1. Make sure Step 2 is done, then **rebuild** (Step 4) so the built app contains your address and public key. Install it.
2. Edit \`zimo_scribe/version.py\`: set \`__version__ = "1.0.1"\`.
3. On your PC:

\`\`\`bash
python tools/release.py pack-app
python tools/release.py pack-engine
python tools/release.py publish --min-version 1.0.1 --grace-days 10 \\
   --notes-file tools/release-notes.example.json \\
   --upload YOURUSER@YOUR_VPS_IP:/var/www/updates/clipscript/
\`\`\`

4. Open the installed 1.0.0 app → within moments you see the **daily dialog with "10 days"** (section 8). Click *Update now* → *Restart now*. The version in Settings → About is now 1.0.1.
5. To see the **locked** state without waiting 10 days, publish once with \`--grace-days 0\`, or set a small number.
6. To test the **offline file**: take \`release/offline/ZimoScribe-update-1.0.1.zimoscribeupdate\` to another PC that still has 1.0.0 and use Settings → Updates → *Install from a file*.

## B3. Everyday work

| You want to… | Do this |
|---|---|
| Fix a bug / change a screen | Edit code → bump \`version.py\` → \`pack-app\` → \`publish --upload …\` |
| A video site broke | \`pack-engine\` → \`publish --upload …\` (silent for users, within a day) |
| Force everyone to update | Add \`--min-version X.Y.Z\` (starts 10 days per user) |
| Change the 10 days | \`--grace-days N\` |
| Explain why in the dialog | \`--notes-file\` (title, why, bullet notes) |
| Ship a new installer | Build on GitHub → \`publish --installer ZimoScribe-Setup-X.Y.Z.exe --min-shell X.Y.Z\` |
| Check health | \`python tools/healthcheck.py --telegram\` (daily, from your PC/VPS) |

## B4. Troubleshooting

| Symptom | Cause and fix |
|---|---|
| YouTube: "wants to check you're human" | Shared/VPN address. Settings → Network → *Use my browser sign-in* (Firefox best). |
| Instagram/X: "needs sign-in" | Same fix. |
| "All download engines failed" | A site changed. \`pack-engine\` + \`publish\` fixes it for everyone. |
| Model download fails | Settings → Speech → set a mirror address, or a proxy in Network. |
| App does not open, mentions WebView2 | Install the Microsoft Edge WebView2 Runtime (a message box offers the link). Built into recent Windows 10/11. |
| Windows SmartScreen warns | Normal for new unsigned programs: *More info → Run anyway*. A code-signing certificate removes it (paid). |
| AI says "limit reached" | Free quotas are limited. Add a second provider under Settings → AI; Zimo Scribe switches automatically. |
| No update appears | Run \`python tools/release.py verify\`; open \`https://updates.YOURDOMAIN.com/clipscript/manifest.json\` in a browser; check Cloudflare cache rule (server/README.md §3). |

## B5. Honest limits of this first version

* **Windows only.** (The code is cross-platform, but the build and installer are Windows.)
* **Speaker labels are manual.** Automatic "who said what" needs heavy extra models, so this version gives you fast manual labels instead.
* **Video sites change often.** Downloads depend on yt-dlp. That is why updates from your own server exist.
* **AI features depend on the free tiers** of the providers (Gemini by default). They can run out; the fallback chain helps.
* **Interface language:** English. Adding another is one file (see README → *Adding a language*). Transcription and translation support ~100 languages.
* **Not yet tried on a real Windows machine when this guide was written.** The first GitHub build and the checklist in B2 are the real test; expect a round of small fixes.
* Use it for content you have the right to process; each site's terms and your local law apply.
`;

function render() {
  let out = HEAD;
  let fig = 0;
  for (const s of sections) {
    out += `\n## ${s.title}\n\n${s.intro}\n`;
    for (const f of s.figures) {
      fig++;
      out += `\n### Figure ${fig}. ${f.title}\n\n![${f.title}](screens/${f.id}.png)\n\n`;
      f.callouts.forEach((c, i) => { out += `${i + 1}. **${c.label}.** ${c.text}\n`; });
    }
  }
  return out + TAIL;
}

function renderTour() {
  let out = renderReal(), fig = 0;
  for (const s of sections) {
    const figs = s.figures.filter((f) => f.readme !== false);
    out += `\n### ${s.title.replace(/^\d+\.\s*/, '')}\n\n${s.intro}\n`;
    for (const f of figs) {
      fig++;
      out += `\n#### Screenshot ${fig}: ${f.title}\n\n<p align="center"><img src="docs/screens/${f.id}.png" alt="Zimo Scribe screenshot: ${f.title.replace(/"/g, '')}" width="860"></p>\n\n`;
      f.callouts.forEach((c, i) => { out += `${i + 1}. **${c.label}.** ${c.text}\n`; });
    }
  }
  return out;
}


/* ---------------------------------------------------------------- real Windows screenshots (taken from the built app, then annotated by build-real.js) */
const R = (id, src, title, intro, callouts) => ({ id, src, title, intro, callouts });
const real = [
  R('real-welcome-1', 'welcome-1.png', 'First start on Windows: welcome', null, [
    { box: [228, 396, 712, 154], label: 'Three promises', text: 'Paste a link and get the words; speech recognition runs on your computer and nothing is uploaded; free with no account.', dir: 'b' },
    { box: [520, 306, 126, 10], label: 'Progress', text: 'Four short steps. The filled part shows where you are.', dir: 'r' },
    { box: [227, 567, 95, 40], label: 'Skip tour', text: 'Go straight to the app. Every choice can be changed later in Settings.', dir: 't' },
    { box: [825, 567, 115, 52], label: 'Next', text: 'Continue to the next step.', dir: 't' }]),
  R('real-welcome-2', 'welcome-2.png', 'First start on Windows: language and theme', null, [
    { box: [373, 422, 420, 40], label: 'Interface language', text: 'English is the default. Choose another interface language here. Transcription and translation still cover about 100 languages.', dir: 'b' },
    { box: [373, 506, 420, 42], label: 'Theme', text: 'Match my PC follows the Windows light or dark setting. Or force Light or Dark.', dir: 'b' },
    { box: [226, 569, 66, 40], label: 'Back', text: 'Return to the previous step.', dir: 't' }]),
  R('real-welcome-3', 'welcome-3.png', 'First start on Windows: choose a speech model', null, [
    { box: [226, 338, 714, 70], label: 'Fast (145 MB)', text: 'Smallest download. Good for quick drafts and clear audio.', dir: 'l' },
    { box: [226, 418, 714, 70], label: 'Balanced (484 MB, recommended)', text: 'The best choice for most videos on a normal laptop.', dir: 'l' },
    { box: [226, 498, 714, 70], label: 'Best (1620 MB)', text: 'For hard audio, strong accents or background music. Slower and uses more memory.', dir: 'l' },
    { box: [340, 578, 490, 24], label: 'Downloads once, in the background', text: 'You can start using the app right away. After the model is on your PC, transcription works offline.', dir: 'r' }]),
  R('real-welcome-4', 'welcome-4.png', 'First start on Windows: optional AI key', null, [
    { box: [353, 421, 460, 40], label: 'Get a free key', text: 'Opens the Google page where you create a free Gemini key in about a minute.', dir: 'r' },
    { box: [353, 471, 460, 40], label: 'Paste your key', text: 'The key is stored in the Windows credential store, not in a text file.', dir: 'r' },
    { box: [615, 563, 114, 42], label: 'Maybe later', text: 'Transcription never needs a key. Only summaries, chapters, translation and chat do.', dir: 't' },
    { box: [738, 563, 202, 52], label: 'Start using Zimo Scribe', text: 'Saves the key (if you pasted one) and opens the home screen.', dir: 't' }]),
];

function renderReal() {
  let out = `\n### Real screenshots from the Windows app\n\nThese four pictures were taken from the installed Windows program on first start.\n`;
  real.forEach((f, i) => {
    out += `\n#### Windows screenshot ${i + 1}: ${f.title.replace('First start on Windows: ', '')}\n\n<p align="center"><img src="docs/screens/${f.id}.png" alt="Zimo Scribe on Windows, first start: ${f.title.replace('First start on Windows: ', '')}" width="860"></p>\n\n`;
    f.callouts.forEach((c, j) => { out += `${j + 1}. **${c.label}.** ${c.text}\n`; });
  });
  return out;
}

module.exports = { sections, render, renderTour, real };
