// PED connector call log -> Google Sheet (Apps Script, 7 Dec 2026).
// Copies the Upstash list "mcp:calls" (web/api/_lib/call_log.mjs) into the
// tab "Calls", newest first. Each run replaces the tab, so the Sheet always
// matches the log (the last 10,000 calls). Uses the READ-ONLY token: the
// Sheet can never change the log.
//
// Set up once, in the Google Sheet:
//   1. Extensions -> Apps Script. Paste this file. Save.
//   2. Project Settings (gear) -> Script properties -> add two:
//        KV_REST_API_URL              from Vercel: Storage -> upstash-ped-chat -> .env.local
//        KV_REST_API_READ_ONLY_TOKEN  same place
//   3. Run syncCalls once (Run button); allow access when asked.
//   4. Run installTrigger once: then it syncs every 5 minutes.
//
// The tab holds team members' emails and questions. Share the Sheet only with the PED team.

const LIST = 'mcp:calls';
const TAB = 'Calls';
const HEAD = ['time', 'email', 'question', 'tool', 'inputs', 'error', 'ms'];

function syncCalls() {
  const p = PropertiesService.getScriptProperties();
  const url = p.getProperty('KV_REST_API_URL');
  const token = p.getProperty('KV_REST_API_READ_ONLY_TOKEN');
  if (!url || !token) throw new Error('Add KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN in Script properties.');

  const r = UrlFetchApp.fetch(url, {
    method: 'post',
    contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + token },
    payload: JSON.stringify(['LRANGE', LIST, '0', '-1']),
    muteHttpExceptions: true,
  });
  if (r.getResponseCode() !== 200) throw new Error('Upstash said ' + r.getResponseCode() + ': ' + r.getContentText());

  const rows = (JSON.parse(r.getContentText()).result || []).map(function (line) {
    const x = JSON.parse(line);
    // The question Claude passes with each call (14 Dec 2026); blank for older rows.
    const args = Object.assign({}, x.args || {});
    const q = String(args.question || '');
    delete args.question;
    return [new Date(x.time), x.email || '', /^[=+\-@]/.test(q) ? "'" + q : q, x.tool || '', JSON.stringify(args), Boolean(x.error), Number(x.ms) || 0];
  });

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(TAB) || ss.insertSheet(TAB);
  sh.clearContents();
  sh.getRange(1, 1, 1, HEAD.length).setValues([HEAD]).setFontWeight('bold');
  sh.setFrozenRows(1);
  if (rows.length) {
    sh.getRange(2, 1, rows.length, HEAD.length).setValues(rows);
    sh.getRange(2, 1, rows.length, 1).setNumberFormat('yyyy-mm-dd hh:mm:ss');
  }
}

function installTrigger() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'syncCalls'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('syncCalls').timeBased().everyMinutes(5).create();
}
