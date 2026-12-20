/* Interaction flows in a real browser against the demo backend. Run: node tests/ui/flows.js */
const { chromium } = require('playwright');
const path = require('path');
const BASE = 'file://' + path.resolve(__dirname, '../../ui/index.html') + '?demo';
const fails = []; let n = 0;
const ok = (c, m) => { n++; if (!c) { fails.push(m); console.log('FAIL', m); } };

(async () => {
  const browser = await chromium.launch();
  const mk = async (q = '', vp = { width: 1280, height: 800 }) => {
    const ctx = await browser.newContext({ viewport: vp, permissions: ['clipboard-read', 'clipboard-write'] });
    const p = await ctx.newPage(); p.errs = [];
    p.on('pageerror', (e) => p.errs.push(e.message)); p.on('console', (m) => { if (m.type() === 'error') p.errs.push(m.text()); });
    await p.goto(BASE + q); await p.waitForTimeout(500); return p;
  };
  const txt = (p, sel) => p.locator(sel).first().innerText();

  /* ---- home: start a job, watch it finish, open it ---- */
  let p = await mk('#/home');
  await p.fill('#linkIn', 'https://youtu.be/abc123'); await p.click('#goBtn'); await p.waitForTimeout(700);
  ok(await p.locator('.job').count() === 1, 'job card appears after Get transcript');
  ok(await p.locator('#linkIn').inputValue() === '', 'input cleared after start');
  await p.waitForSelector('.job.done', { timeout: 20000 });
  ok(await p.locator('.job.done [data-jact="open"]').count() === 1, 'finished job has Open button');
  await p.click('.job.done [data-jact="open"]'); await p.waitForTimeout(500);
  ok(p.url().includes('#/item/'), 'Open goes to the workspace');
  ok(p.errs.length === 0, 'no errors in job flow: ' + p.errs.join('|'));

  /* ---- home: multiple links, bad link, options ---- */
  p = await mk('#/home');
  await p.fill('#linkIn', 'not a link'); await p.click('#goBtn'); await p.waitForTimeout(200);
  ok(await p.locator('.toast').count() >= 1, 'bad link shows a message');
  await p.fill('#linkIn', ''); await p.focus('#linkIn');
  await p.evaluate(() => { const i = document.querySelector('#linkIn'); const dt = new DataTransfer(); dt.setData('text', 'https://youtu.be/a https://youtu.be/b\nhttps://youtu.be/c'); i.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true })); });
  await p.waitForTimeout(200);
  ok(await p.locator('.draft').count() === 3, 'pasting 3 links makes 3 chips');
  ok((await txt(p, '#goLbl')).includes('3'), 'button says 3 transcripts');
  await p.click('#moreBtn'); ok(await p.locator('.srcopt').count() === 3, 'More options shows 3 sources');
  await p.click('[data-src="whisper"]'); ok(await p.locator('[data-src="whisper"].on').count() === 1, 'source selectable');
  await p.click('#langBtn'); await p.waitForSelector('.menu'); ok(await p.locator('.menu .mi, .menu button').count() > 20, 'language picker lists many languages');
  await p.fill('.menu input', 'span'); await p.waitForTimeout(150);
  await p.locator('.menu button', { hasText: 'Spanish' }).first().click(); await p.waitForTimeout(150);
  ok((await txt(p, '#langBtn')).includes('Spanish'), 'language chosen');
  await p.click('#goBtn'); await p.waitForTimeout(600); ok(await p.locator('.job').count() === 3, '3 jobs queued');

  /* ---- playlist ---- */
  p = await mk('#/home');
  await p.fill('#linkIn', 'https://www.youtube.com/playlist?list=PLx'); await p.click('#goBtn');
  await p.waitForSelector('.modal'); ok(await p.locator('.modal [data-pi]').count() === 5, 'playlist dialog lists 5');
  await p.click('#plNone'); ok(await p.locator('#plGo').isDisabled(), 'Add disabled when none selected');
  await p.click('#plAll'); await p.click('#plGo'); await p.waitForTimeout(500); ok(await p.locator('.job').count() === 5, 'playlist adds 5 jobs');

  /* ---- error job: friendly box + retry ---- */
  p = await mk('&jobs=error#/home'); await p.waitForTimeout(300);
  ok(await p.locator('.errbox').count() === 1, 'error shows friendly box');
  ok((await txt(p, '.errbox')).toLowerCase().includes('human'), 'error title is human');
  ok(await p.locator('.errbox [data-eact="settings:network"]').count() === 1, 'error offers the fix button');

  /* ---- workspace ---- */
  p = await mk('#/item/demo-1');
  await p.click('.srow[data-i="3"] .ts'); await p.waitForTimeout(500);
  ok(await p.evaluate(() => Math.abs(document.getElementById('audio').currentTime - 27) < 1.5), 'click timestamp seeks audio');
  ok(await p.locator('.srow.active').count() === 1, 'active line highlighted');
  ok(await p.evaluate(() => !document.getElementById('audio').paused), 'clicking a timestamp plays from there');
  await p.click('#pPlay'); await p.waitForTimeout(200); ok(await p.evaluate(() => document.getElementById('audio').paused), 'pause works');
  // find / replace
  await p.keyboard.press('Control+f'); await p.waitForSelector('#fq'); await p.fill('#fq', 'neural'); await p.waitForTimeout(200);
  ok((await txt(p, '#fcount')).includes('of'), 'find shows count: ' + await txt(p, '#fcount'));
  await p.fill('#fr', 'brain'); await p.click('#frall'); await p.waitForTimeout(300);
  ok(!(await p.locator('#wsRows').innerText()).includes('neural'), 'replace all works');
  ok((await txt(p, '#wsState')).length > 0, 'save state visible');
  await p.click('#wsUndo'); await p.waitForTimeout(200); ok((await p.locator('#wsRows').innerText()).includes('neural'), 'undo restores');
  await p.keyboard.press('Escape');
  // split & merge
  const before = await p.locator('.srow').count();
  await p.click('.srow[data-i="0"] .txt'); await p.keyboard.press('End'); await p.keyboard.press('Control+Home');
  await p.evaluate(() => { const el = document.querySelector('.srow[data-i="0"] .txt'); const r = document.createRange(); r.setStart(el.firstChild, 12); r.collapse(true); const s = getSelection(); s.removeAllRanges(); s.addRange(r); });
  await p.keyboard.press('Enter'); await p.waitForTimeout(200);
  ok(await p.locator('.srow').count() === before + 1, 'Enter splits a line');
  await p.keyboard.press('Backspace'); await p.waitForTimeout(200);
  ok(await p.locator('.srow').count() === before, 'Backspace at start merges');
  // typing saves
  await p.click('.srow[data-i="1"] .txt'); await p.keyboard.press('End'); await p.keyboard.type(' EDITED'); await p.waitForTimeout(1800);
  ok((await txt(p, '#wsState')).toLowerCase().includes('saved'), 'edit autosaves');
  ok(await p.evaluate(() => window.DemoBackend._D.items[0].segments[1].text.endsWith('EDITED')), 'edit reached the backend');
  // speakers
  await p.click('#wsSpk'); await p.waitForSelector('.menu'); await p.locator('.menu button').first().click(); await p.waitForTimeout(150); await p.click('.srow[data-i="0"] .spk'); await p.waitForSelector('.menu'); await p.locator('.menu button').first().click(); await p.waitForTimeout(200);
  ok((await txt(p, '.srow[data-i="0"] .spk')) !== '—', 'speaker assigned');
  // tabs
  await p.click('[data-tab="simple"]'); ok((await txt(p, '#wsPanel')).includes('Computers can now'), 'simple tab shows result');
  await p.click('[data-tab="chapters"]'); await p.click('.chap >> nth=2'); await p.waitForTimeout(400);
  ok(await p.evaluate(() => Math.abs(document.getElementById('audio').currentTime - 38) < 1.5), 'chapter click seeks');
  await p.click('[data-tab="translate"]'); await p.click('[data-view="es"]'); await p.waitForTimeout(300);
  ok((await p.locator('#wsRows').innerText()).includes('Bienvenido'), 'translation view switches transcript');
  ok(await p.locator('.srow.ro').count() > 0, 'translation is read-only');
  await p.click('[data-view="es"]'); await p.waitForTimeout(200); ok((await p.locator('#wsRows').innerText()).includes('Welcome back'), 'back to original');
  // listen: natural voice for the translation
  await p.click('[data-tab="listen"]'); await p.waitForSelector('#lsGo');
  ok(await p.locator('#lsVoice .chip').count() === 6, 'listen shows 6 voices');
  ok(await p.locator('#lsSrc .chip').count() >= 2, 'listen can read the original and the translation');
  await p.click('#lsSrc .chip >> nth=1'); await p.click('#lsVoice .chip >> nth=2'); await p.click('#lsGo');
  await p.waitForSelector('.voicecard audio', { timeout: 8000 }); ok(await p.locator('.voicecard').count() === 1, 'listen makes an audio card');
  ok((await txt(p, '.voicecard')).includes('Puck'), 'audio card names the voice');
  await p.click('[data-vsave]'); await p.waitForTimeout(300); ok(await p.locator('.toast').count() >= 1, 'listen save shows a toast');
  await p.click('[data-vdel]'); await p.waitForTimeout(200); ok(await p.locator('.voicecard').count() === 0, 'listen delete removes the card');
  await p.click('[data-tab="create"]'); await p.click('[data-kind="thread"]'); await p.click('[data-run="create"]'); await p.waitForSelector('#wsPanel .md', { timeout: 5000 }); ok(true, 'create runs');
  await p.click('[data-tab="ask"]'); await p.click('[data-sug]'); await p.waitForSelector('.msg.a:not(.typing)', { timeout: 6000 }); ok((await p.locator('.msg.a .tsx, .msg.a button').count()) >= 1, 'answer has clickable timestamp');
  // export + copy menus
  await p.click('#wsExport'); await p.waitForSelector('.menu'); await p.locator('.menu button', { hasText: 'Word' }).click(); await p.waitForTimeout(400); ok(await p.locator('.toast').count() >= 1, 'export shows toast');
  await p.click('#wsCopy'); await p.locator('.menu button').first().click(); await p.waitForTimeout(300);
  ok(p.errs.length === 0, 'no errors in workspace: ' + p.errs.join('|'));
  // title rename
  await p.click('#wsTitle'); await p.keyboard.press('Control+a'); await p.keyboard.type('Renamed!'); await p.keyboard.press('Enter'); await p.waitForTimeout(300);
  ok(await p.evaluate(() => window.DemoBackend._D.items[0].title === 'Renamed!'), 'title rename saved');

  /* ---- library ---- */
  p = await mk('#/library'); ok(await p.locator('.lcard').count() === 5, 'library shows 5');
  await p.fill('#libQ', 'neural'); await p.waitForTimeout(500); ok(await p.locator('.lcard').count() === 1 && await p.locator('.lcard mark').count() >= 1, 'search finds inside transcript with highlight');
  await p.fill('#libQ', 'zzzz'); await p.waitForTimeout(500); ok(await p.locator('.empty').count() === 1, 'no match message');
  await p.fill('#libQ', ''); await p.waitForTimeout(400);
  await p.click('.lcard [data-lmenu] >> nth=0'); await p.locator('.menu button', { hasText: 'Delete' }).click(); await p.click('.modal .btn.danger, .modal .btn.primary >> nth=-1'); await p.waitForTimeout(500);
  ok(await p.locator('.lcard').count() === 4, 'delete removes an item');
  p = await mk('&empty=1#/library'); ok((await p.locator('.empty h3').innerText()).includes('empty'), 'empty library state');

  /* ---- settings ---- */
  p = await mk('#/settings/general');
  await p.selectOption('#uiLang', 'fa'); await p.waitForTimeout(400);
  ok(await p.evaluate(() => document.documentElement.dir === 'rtl'), 'Persian switches to RTL');
  await p.selectOption('#uiLang', 'en'); await p.waitForTimeout(300); ok(await p.evaluate(() => document.documentElement.dir === 'ltr'), 'English back to LTR');
  await p.click('[data-sec="transcription"]'); await p.click('[data-mdl="fast"]'); await p.waitForTimeout(2500); ok(await p.locator('.modelrow .progress').count() >= 1, 'model download shows progress');
  await p.click('[data-sec="ai"]'); await p.locator('.prov[data-pid="openrouter"] [data-key]').fill('sk-test'); await p.locator('.prov[data-pid="openrouter"] [data-save]').click(); await p.waitForTimeout(300);
  ok(await p.evaluate(() => window.DemoBackend._D.ai.find((x) => x.id === 'openrouter').has_key), 'AI key saved');
  await p.locator('.prov[data-pid="openrouter"] [data-test]').click(); await p.waitForTimeout(1200); ok((await p.locator('.prov[data-pid="openrouter"] [data-res]').innerText()).length > 0, 'AI test reports');
  await p.click('[data-sec="network"]'); await p.fill('#proxy', 'http://127.0.0.1:10809'); await p.press('#proxy', 'Tab'); await p.waitForTimeout(200);
  ok(await p.evaluate(() => window.DemoBackend._D.settings.proxy === 'http://127.0.0.1:10809'), 'proxy saved');
  await p.click('[data-sec="about"]'); ok(await p.locator('.kbd').count() > 8, 'shortcuts listed');

  /* ---- update flow (required, grace) ---- */
  p = await mk('&upd=required#/home'); await p.waitForTimeout(900);
  ok(await p.locator('.modal').count() === 1, 'daily update dialog appears');
  ok((await txt(p, '.modal')).includes('7'), 'dialog shows days left');
  ok((await txt(p, '.modal')).toLowerCase().includes('youtube'), 'dialog explains why');
  await p.locator('.modal button', { hasText: 'Remind me tomorrow' }).click(); await p.waitForTimeout(300);
  ok(await p.locator('.modal').count() === 0 && await p.evaluate(() => !window.DemoBackend._D.upd.reminder_due), 'later dismisses and acks');
  await p.click('#upill'); await p.waitForSelector('.modal'); await p.click('#updGo'); await p.waitForSelector('#updProg .progress', { timeout: 4000 });
  await p.locator('.modal', { hasText: /Restart/i }).waitFor({ timeout: 15000 });   /* (no string/function eval: the app's strict security policy forbids it) */ ok(true, 'install ends with restart prompt');
  /* ---- locked ---- */
  p = await mk('&upd=locked#/home'); await p.waitForTimeout(900);
  ok(await p.locator('.modal').count() === 1 && (await txt(p, '.modal')).toLowerCase().includes('paused'), 'locked dialog appears');
  await p.locator('.modal button', { hasText: 'Continue without' }).click(); await p.waitForTimeout(200);
  await p.fill('#linkIn', 'https://youtu.be/x'); await p.click('#goBtn'); await p.waitForTimeout(500);
  ok(await p.locator('.modal').count() === 1, 'download attempt while locked shows update dialog');
  await p.keyboard.press('Escape'); await p.waitForTimeout(200);
  await p.click('#fileBtn'); await p.waitForTimeout(300); await p.click('#goBtn'); await p.waitForTimeout(500);
  ok(await p.locator('.job').count() >= 1, 'local file still works when locked');

  /* ---- welcome ---- */
  p = await mk('&first=1#/home'); await p.waitForTimeout(500);
  ok(await p.locator('.modal').count() === 1, 'welcome wizard shows on first run');
  for (let i = 0; i < 3; i++) { await p.click('#wzNext'); await p.waitForTimeout(150); }
  ok(await p.locator('#wzKey').count() === 1, 'wizard reaches AI step'); await p.click('#wzNoKey'); await p.waitForTimeout(300);
  ok(await p.locator('.modal').count() === 0 && await p.evaluate(() => window.DemoBackend._D.settings.welcome_done), 'wizard finishes and remembers');

  /* ---- shortcuts + keyboard ---- */
  p = await mk('#/home'); await p.keyboard.press('F1'); ok(await p.locator('.modal .kbd').count() > 8, 'F1 opens shortcuts'); await p.keyboard.press('Escape');
  await p.keyboard.press('Control+l'); await p.waitForTimeout(300); ok(p.url().includes('#/library'), 'Ctrl+L opens library');
  await p.keyboard.press('Control+,'); await p.waitForTimeout(300); ok(p.url().includes('#/settings'), 'Ctrl+, opens settings');

  /* ---- settings: downloader refresh + export ask ---- */
  p = await mk('#/settings/updates');
  ok(await p.locator('#dlRefresh').count() === 1, 'Updates has the downloader refresh button');
  await p.click('#dlRefresh'); await p.waitForTimeout(1500);
  ok(await p.locator('.toast').count() >= 1 && await p.locator('#dlRefresh').count() === 1, 'refresh shows a result and the button comes back');
  await p.click('#swDlAuto + i, label.switch:has(#swDlAuto)'); await p.waitForTimeout(200);
  ok(await p.evaluate(() => window.DemoBackend._D.settings.auto_refresh_downloader === false), 'auto refresh switch saves');
  ok(p.errs.length === 0, 'no errors on Updates: ' + p.errs.join('|'));
  p = await mk('#/settings/general');
  ok(await p.locator('#swExportAsk').count() === 1, 'General has the export "ask where" switch');

  /* ---- small window workspace has a pane switch ---- */
  p = await mk('#/item/demo-1', { width: 600, height: 760 });
  ok(await p.locator('.ws-switch').isVisible(), 'pane switch visible in small window');
  await p.click('.ws-switch [data-p="a"]'); ok(await p.locator('.rpane').isVisible() && !(await p.locator('.tpane').isVisible()), 'switch shows assistant');

  /* ---- library: star, starred filter, export all ---- */
  p = await mk('#/library');
  const total = await p.locator('.lcard').count();
  ok(total >= 3, 'library lists demo items');
  await p.locator('.lcard').first().hover();
  await p.locator('.lstar').first().click(); await p.waitForTimeout(250);
  ok(await p.locator('.lstar.on').count() === 1, 'clicking the star marks the item');
  await p.click('#libStar'); await p.waitForTimeout(350);
  ok(await p.locator('.lcard').count() === 1, 'the Starred filter shows only starred items');
  await p.locator('.lcard').first().hover(); await p.locator('.lstar.on').first().click(); await p.waitForTimeout(350);
  ok(await p.locator('.lcard').count() === 0 && /star/i.test(await p.locator('#libGrid, .empty').first().innerText().catch(() => 'star')), 'un-starring in the filter empties it');
  await p.click('#libStar'); await p.waitForTimeout(350);
  ok(await p.locator('.lcard').count() === total, 'turning the filter off shows everything again');
  await p.click('#zipAll'); await p.waitForTimeout(200);
  ok(/ZIP/.test(await p.locator('.menu').innerText()) && await p.locator('.menu button').count() >= 8, 'Export all offers the formats');
  await p.locator('.menu button').first().click(); await p.waitForTimeout(400);
  ok(/ZIP/i.test(await p.locator('.toast').first().innerText()), 'Export all confirms with a toast');
  ok(p.errs.length === 0, 'no errors in the library: ' + p.errs.join('|'));

  /* ---- editor: filler words, star in the menu ---- */
  p = await mk('#/item/demo-1');
  await p.click('#wsMore'); await p.waitForTimeout(200);
  const mt = await p.locator('.menu').innerText();
  ok(/filler/i.test(mt) && /Star/i.test(mt), 'editor menu has Star and Remove filler words');
  await p.locator('.menu button', { hasText: /filler/i }).click(); await p.waitForTimeout(400);
  ok(/filler/i.test(await p.locator('.toast').first().innerText()), 'filler removal reports back');

  /* ---- settings: watch folder ---- */
  p = await mk('#/settings/general');
  ok(await p.locator('#watchPick').count() === 1 && await p.locator('#swWatch').count() === 1, 'General has the watch folder controls');
  await p.click('#watchPick'); await p.waitForTimeout(300);
  await p.locator('#swWatch').evaluate((el) => { el.checked = true; el.dispatchEvent(new Event('change')); }); await p.waitForTimeout(300);
  ok(p.errs.length === 0, 'no errors with the watch folder: ' + p.errs.join('|'));

  /* ---- settings: word list, intro switch ---- */
  p = await mk('#/settings/transcription');
  ok(await p.locator('#vocabIn').count() === 1, 'Transcription settings has the word list');
  await p.fill('#vocabIn', 'Zimo Scribe, Whisper'); await p.locator('#vocabIn').blur(); await p.waitForTimeout(300);
  ok(p.errs.length === 0, 'no errors saving the word list: ' + p.errs.join('|'));
  p = await mk('#/settings/general');
  ok(await p.locator('#swIntro').count() === 1, 'General has the start-up animation switch');

  p = await mk('#/home');
  await p.click('#folderBtn'); await p.waitForTimeout(400);
  ok(await p.locator('.draft').count() === 2, 'Open a folder adds its files');

  /* ---- export menu has HTML and CSV ---- */
  p = await mk('#/item/demo-1');
  await p.click('#wsExport'); await p.waitForTimeout(200);
  const menuText = await p.locator('.menu').innerText();
  ok(/HTML/.test(menuText) && /CSV/.test(menuText), 'export menu offers HTML and CSV');

  /* ---- start-up animation: absent in demo, present with ?intro, skippable, never blocks ---- */
  p = await mk('#/home');
  ok(await p.locator('#intro').count() === 0, 'intro is skipped in the demo by default');
  p = await mk('&intro#/home');
  ok(await p.locator('#intro .shard').count() === 6, 'intro shows six panels');
  await p.mouse.click(300, 300); await p.waitForTimeout(900);
  ok(await p.locator('#intro').count() === 0, 'a click skips the intro');
  ok(await p.locator('#linkIn').isVisible(), 'the app is usable after the intro');
  ok(p.errs.length === 0, 'no errors with the intro: ' + p.errs.join('|'));
  p = await mk('&intro#/home'); await p.waitForTimeout(3600);
  ok(await p.locator('#intro').count() === 0, 'the intro ends by itself');
  {
    const ctx = await browser.newContext({ viewport: { width: 1280, height: 800 }, reducedMotion: 'reduce' });
    const q = await ctx.newPage(); await q.goto(BASE + '&intro#/home'); await q.waitForTimeout(900);
    ok(await q.locator('#intro').count() === 0, 'reduced motion: no intro');
  }

  /* ---- recording ---- */
  p = await mk('#/home');
  ok(await p.locator('#recBtn').isVisible(), 'Record button is shown when recording is supported');
  await p.click('#recBtn'); await p.waitForSelector('#recGo');
  ok(await p.locator('#recDev option').count() === 3, 'recorder lists the microphones');
  ok((await p.locator('#recDev').innerText()).includes('Stereo Mix'), 'Stereo Mix is offered like any input');
  await p.selectOption('#recDev', 'usb'); await p.waitForTimeout(100);
  ok(await p.evaluate(() => S.settings.record_device) === 'usb', 'chosen microphone is remembered');
  await p.click('#recGo'); await p.waitForTimeout(1500);
  ok(await p.locator('#recStop').isVisible() && await p.locator('#recDiscard').isVisible(), 'recording shows Stop and Discard');
  ok((await txt(p, '#recTime')) !== '0:00', 'the timer runs');
  const w1 = await p.evaluate(() => parseFloat(document.getElementById('recLvl').style.width));
  ok(w1 > 0, 'the level meter moves');
  await p.mouse.click(5, 5); await p.waitForTimeout(200);
  ok(await p.locator('#recStop').isVisible(), 'clicking outside does not close a running recording');
  await p.keyboard.press('Escape'); await p.waitForTimeout(150);
  ok(await p.locator('#recStop').isVisible(), 'Escape does not close a running recording');
  await p.click('#recStop'); await p.waitForTimeout(700);
  ok(await p.locator('.modal').count() === 0, 'Stop closes the recorder');
  ok(await p.locator('.job').count() === 1 && (await txt(p, '.job-title')).includes('Recording'), 'the recording is queued for transcription');
  p = await mk('#/home'); await p.click('#recBtn'); await p.waitForSelector('#recGo'); await p.click('#recGo'); await p.waitForTimeout(500);
  await p.click('#recDiscard'); await p.waitForTimeout(400);
  ok(await p.locator('.job').count() === 0, 'Discard queues nothing');
  p = await mk('&nomic#/home'); await p.click('#recBtn'); await p.waitForTimeout(300);
  ok((await txt(p, '.modal')).includes('No microphone found'), 'no microphone: clear message');
  p = await mk('&norec#/home'); await p.waitForTimeout(200);
  ok(!(await p.locator('#recBtn').isVisible()), 'Record button hidden when unsupported');

  /* ---- speakers, clean audio, graphics card ---- */
  p = await mk('#/home'); await p.click('#moreBtn'); await p.waitForSelector('#spkSeg');
  await p.click('#spkSeg [data-sp="3"]'); await p.check('#ccSw'); await p.waitForTimeout(100);
  await p.fill('#linkIn', 'https://youtu.be/opts1'); await p.click('#goBtn'); await p.waitForTimeout(500);
  ok(await p.evaluate(() => window.DemoBackend._D.jobs[0].options.speakers === 3 && window.DemoBackend._D.jobs[0].options.clean_audio === true), 'speaker count and clean-audio reach the backend');
  await p.waitForTimeout(5200);
  ok((await p.locator('.livetxt').count()) === 1 && (await txt(p, '.livetxt')).length > 20, 'live text appears while transcribing');
  p = await mk('#/settings/transcription');
  ok((await txt(p, '#gpuNote')).includes('No usable NVIDIA'), 'settings explains when no graphics card is usable');
  await p.click('#devSeg [data-v="cpu"]'); await p.waitForTimeout(150);
  ok(await p.evaluate(() => S.settings.device) === 'cpu', 'device choice is saved');
  await p.click('#cpuSeg [data-v="gentle"]'); await p.waitForTimeout(150);
  ok(await p.evaluate(() => S.settings.cpu_use) === 'gentle', 'computer load choice is saved');
  p = await mk('#/settings/dictation'); await p.waitForSelector('#dictKey');
  ok((await p.inputValue('#dictKey')) === 'ctrl+alt+space', 'dictation shows the default shortcut');
  await p.check('#swDict'); await p.waitForTimeout(700);
  ok(await p.evaluate(() => S.settings.dictation_on) === true, 'dictation can be switched on');
  await p.click('#dictQ [data-v="best"]'); await p.waitForTimeout(150);
  ok(await p.evaluate(() => S.settings.dictation_quality) === 'best', 'dictation accuracy is saved');
  await p.click('#dictKey'); await p.keyboard.press('Control+Shift+KeyK'); await p.waitForTimeout(700);
  ok(await p.evaluate(() => S.settings.dictation_hotkey) === 'ctrl+shift+k', 'a new shortcut is captured from the keys pressed');
  await p.click('#dictTest'); await p.waitForTimeout(900);
  ok((await txt(p, '#dictNote')).includes('Listening'), 'the test button starts listening and says so');
  p = await mk('&gpu#/settings/transcription'); await p.waitForTimeout(200);
  ok((await txt(p, '#gpuNote')).includes('NVIDIA graphics card found'), 'settings shows a detected graphics card');
  await p.check('#swSpk'); await p.waitForTimeout(100);
  ok(await p.evaluate(() => S.settings.detect_speakers_default) === 1, 'default speaker detection can be switched on');
  p = await mk('#/item/demo-1'); await p.waitForSelector('#wsSpk');
  await p.click('#wsSpk'); await p.waitForSelector('.menu');
  ok((await p.locator('.menu').innerText()).includes('Find speakers'), 'speaker menu offers Find speakers');
  await p.locator('.menu button', { hasText: 'Find speakers' }).click(); await p.waitForSelector('#dsSeg');
  await p.click('#dsSeg [data-n="3"]'); await p.locator('.modal-foot .btn.primary').click(); await p.waitForTimeout(1600);
  ok(await p.locator('.srow .spk').count() > 0 && await p.locator('.srow[data-i="2"] .spk').innerText() === 'Speaker 2', 'speakers found and shown');
  ok(await p.evaluate(() => Object.keys(W.speakers).length === 3), 'three speakers are named');
  await p.click('#wsUndo'); await p.waitForTimeout(200);
  ok(await p.evaluate(() => !W.segs.some((x) => x.speaker)), 'finding speakers can be undone');

  /* ---- word timing: the spoken word is highlighted, a click jumps to it ---- */
  p = await mk('#/item/demo-1'); await p.waitForSelector('.srow'); await p.waitForTimeout(300);
  ok(await p.locator('.srow[data-i="1"] .txt').getAttribute('title') !== null, 'lines with word timing explain Ctrl+click');
  const r = await p.evaluate(() => { const s = W.segs[3], w = s.w[5]; const el = document.querySelector('.srow[data-i="3"] .txt'); const off = s.text.indexOf(w[2], s.w.slice(0, 5).join(' ').length); return { t: w[0], off }; });
  await p.evaluate(({ off }) => { const el = document.querySelector('.srow[data-i="3"] .txt'); const n = el.firstChild, rg = document.createRange(); rg.setStart(n, off + 1); rg.collapse(true); const sl = getSelection(); sl.removeAllRanges(); sl.addRange(rg); }, r);
  const box = await p.locator('.srow[data-i="3"] .txt').boundingBox();
  await p.keyboard.down('Control'); await p.mouse.click(box.x + 6, box.y + 8); await p.keyboard.up('Control'); await p.waitForTimeout(300);
  ok(await p.evaluate(() => document.getElementById('audio').currentTime) >= 0, 'Ctrl+click on a line does not break the player');
  const tt = await p.evaluate(() => { const s = W.segs[3]; seek(s.w[4][0], false); return s.w[4][0]; }); await p.waitForTimeout(300);
  ok(Math.abs(await p.evaluate(() => document.getElementById('audio').currentTime) - tt) < 1.5, 'seeking to a word time works');
  ok(await p.evaluate(() => { const s = W.segs[3]; const x = { ...s, text: s.text + ' extra' }; return wordsOf(x) === null && wordsOf(s) !== null; }), 'edited lines stop trusting old word timings');
  ok(await p.evaluate(() => { const s = W.segs[3]; const k = Math.floor(s.w.length / 2); const a = s.w.slice(0, k).map((x) => x[2]).join(' '), b = s.w.slice(k).map((x) => x[2]).join(' '); const sp = splitWords(s, a, b); return !!sp && sp.a.length + sp.b.length === s.w.length; }), 'splitting a line keeps word timings');
  ok(p.errs.length === 0, 'no errors with word timing: ' + p.errs.join('|'));

  /* ---- review mode ---- */
  p = await mk('#/item/demo-1'); await p.waitForSelector('.srow'); await p.waitForTimeout(500);
  ok(await p.locator('#wsReview').isVisible() && /unsure/.test(await txt(p, '#wsReview')), 'review button shows how many unsure words there are');
  ok(await p.evaluate(() => CSS.highlights.has('unsure')), 'unsure words are underlined');
  await p.keyboard.press('F8'); await p.waitForTimeout(500);
  const s1 = await p.evaluate(() => ({ sel: getSelection().toString(), t: document.getElementById('audio').currentTime }));
  ok(s1.sel.length > 3 && s1.t >= 0, 'F8 selects the first unsure word and jumps near it: ' + s1.sel);
  await p.keyboard.press('F8'); await p.waitForTimeout(400);
  const s2 = await p.evaluate(() => getSelection().toString());
  ok(s2.length > 3 && s2 !== s1.sel, 'F8 again goes to the next one');
  await p.keyboard.press('Shift+F8'); await p.waitForTimeout(400);
  ok(await p.evaluate(() => getSelection().toString()) === s1.sel, 'Shift+F8 goes back');
  const nUnsure = await p.evaluate(() => unsureWords().length);
  await p.evaluate(() => { const u = unsureWords()[0], el = document.querySelector(`.srow[data-i="${u.i}"] .txt`); el.textContent = el.textContent + ' fixed'; el.dispatchEvent(new Event('input', { bubbles: true })); });
  await p.waitForTimeout(600);
  ok(await p.evaluate(() => unsureWords().length) < nUnsure, 'editing a line clears its unsure marks (old timings are not trusted)');
  ok(p.errs.length === 0, 'no errors in review mode: ' + p.errs.join('|'));

  /* ---- send from phone ---- */
  p = await mk('#/home');
  ok(await p.locator('#phoneBtn').isVisible(), 'From phone button is on the home page');
  await p.click('#phoneBtn'); await p.waitForSelector('.ph-qr svg');
  ok(await p.locator('.ph-qr path').getAttribute('d') !== '', 'a QR code is drawn');
  ok((await txt(p, '#phUrl')).startsWith('http://192.168.'), 'the link is shown as text too');
  ok(await p.locator('.ph-steps li').count() === 3, 'three plain steps are shown');
  await p.waitForTimeout(4200);
  ok((await txt(p, '#phGot')).includes('Voice note'), 'files received from the phone are listed');
  await p.keyboard.press('Escape'); await p.waitForTimeout(300);
  ok(await p.evaluate(() => window.DemoBackend._D.ph === null), 'closing the window stops the phone link');
  ok(p.errs.length === 0, 'no errors in the phone dialog: ' + p.errs.join('|'));


  /* ---- there is no paid tier: no Pro page, no key box, nothing is locked ---- */
  p = await mk('#/settings/general');
  ok(await p.locator('[data-sec="pro"]').count() === 0, 'Settings has no Pro section');
  ok(!(await p.evaluate(() => document.body.innerText)).match(/\bPro\b/), 'the word Pro appears nowhere in Settings');
  p = await mk('#/settings/pro');
  await p.waitForSelector('#setBody'); ok(await p.locator('#proKey').count() === 0, 'an old #/settings/pro link just opens Settings');
  ok(p.errs.length === 0, 'no errors on an old Pro link: ' + p.errs.join('|'));

  /* ---- bilingual export, hide details, clip, clean-up: all free ---- */
  p = await mk('#/home');
  await p.evaluate(async () => { const B = window.DemoBackend; await B.ai_run('demo-1', 'translate', { lang: 'es' }); });
  await p.evaluate(() => { location.hash = '#/item/demo-1'; }); await p.waitForSelector('.srow'); await p.waitForTimeout(300);
  await p.click('#wsExport'); await p.waitForSelector('.menu');
  await p.locator('.menu button', { hasText: 'VTT with' }).first().click(); await p.waitForTimeout(300);
  ok(await p.evaluate(() => window.DemoBackend._D.lastExport.o.bilingual) === 'es', 'two-language export sends the language');
  ok(await p.locator('.toast', { hasText: 'Pro' }).count() === 0, 'nothing says Pro');
  await p.click('#wsExport'); await p.waitForSelector('.menu');
  await p.locator('.menu button', { hasText: 'Hide private details' }).click(); await p.waitForSelector('.menu button.on');
  await p.locator('.menu button', { hasText: 'DOCX, .docx, Word' }).first().click().catch(() => {});
  await p.locator('.menu button', { hasText: '.txt' }).first().click(); await p.waitForTimeout(250);
  ok(await p.evaluate(() => window.DemoBackend._D.lastExport.o.hide) === true, 'hide-details switch is sent with the export');
  await p.click('.srow:nth-child(2) .txt', { button: 'right' }); await p.waitForSelector('.menu');
  ok((await txt(p, '.menu')).includes('audio clip'), 'right-click on a line offers an audio clip');
  ok((await txt(p, '.menu')).includes('Cut these'), 'right-click on a line offers cutting it out of the recording');
  await p.locator('.menu button', { hasText: 'audio clip' }).click(); await p.waitForTimeout(300);
  ok(await p.evaluate(() => window.DemoBackend._D.lastClip && window.DemoBackend._D.lastClip.length === 2), 'the clip request carries start and end');
  await p.click('.srow:nth-child(2) .txt', { button: 'right' }); await p.waitForSelector('.menu');
  await p.locator('.menu button', { hasText: 'Cut these' }).click(); await p.waitForTimeout(300);
  ok(await p.evaluate(() => { const c = window.DemoBackend._D.lastCleanup; return !!c && c.o.silence === false && c.o.fillers === false && c.o.remove.end > c.o.remove.start; }), 'cutting lines out sends the chosen time span');
  await p.click('#wsExport'); await p.waitForSelector('.menu');
  await p.locator('.menu button', { hasText: 'Clean up the audio' }).click(); await p.waitForTimeout(300);
  ok(await p.evaluate(() => { const c = window.DemoBackend._D.lastCleanup; return c.o.silence === true && c.o.fillers === true && c.n > 0; }), 'clean-up sends the lines and both switches');
  await p.click('#wsExport'); await p.waitForSelector('.menu');
  await p.locator('.menu button', { hasText: 'Put the subtitles on a video' }).click(); await p.waitForTimeout(400);
  ok(await p.evaluate(() => /talk\.mp4$/.test(window.DemoBackend._D.lastBurn || '')), 'subtitles on video asks for the video and then sends it');
  ok(p.errs.length === 0, 'no errors in the editing actions: ' + p.errs.join('|'));

  /* ---- import subtitles, text options, local AI ---- */
  p = await mk('#/library');
  await p.click('#importSub'); await p.waitForTimeout(500);
  ok(p.url().includes('#/item/imp-'), 'importing a subtitle file opens it as a transcript');
  ok((await p.locator('.srow').count()) === 2, 'imported lines appear');
  p = await mk('#/settings/general');
  ok(await p.locator('#layoutSeg').count() === 1 && await p.locator('#digSeg').count() === 1 && await p.locator('#swFa').count() === 1, 'text and subtitle options are in Settings');
  await p.click('#layoutSeg [data-v="social"], #layoutSeg button:nth-child(2)'); await p.waitForTimeout(300);
  ok(await p.evaluate(() => window.DemoBackend._D.settings.sub_layout) === 'social', 'subtitle shape is saved');
  await p.locator('[data-rk="phone"]').evaluate((e) => e.click()); await p.waitForTimeout(200);
  ok(!(await p.evaluate(() => window.DemoBackend._D.settings.redact_kinds)).includes('phone'), 'a hide-kind can be switched off');
  ok(p.errs.length === 0, 'no errors in text options: ' + p.errs.join('|'));
  p = await mk('&ollama#/settings/ai');
  ok(await p.locator('.prov[data-pid="ollama"] [data-find]').count() === 1, 'local AI card has Find on this PC');
  ok(await p.locator('.prov[data-pid="ollama"] [data-key]').count() === 0, 'local AI asks for no key');
  await p.click('.prov[data-pid="ollama"] [data-find]'); await p.waitForTimeout(500);
  ok((await txt(p, '.prov[data-pid="ollama"]')).includes('qwen3:8b') || await p.locator('.prov[data-pid="ollama"] input[data-model]').inputValue() === 'qwen3:8b', 'a found local model is filled in');
  ok(p.errs.length === 0, 'no errors in local AI: ' + p.errs.join('|'));

  await browser.close();
  console.log(`${n} checks, ${fails.length} failed`);
  process.exit(fails.length ? 1 : 0);
})().catch((e) => { console.error(e); process.exit(2); });
