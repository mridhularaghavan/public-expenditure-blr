// Live site "Ask about your ward" questions -> Google Sheet (Apps Script, 14 Dec 2026).
// Copies the Upstash list "chat:questions" (web/api/_lib/ask_store.mjs) into the
// tab "Questions", newest first. Each run replaces the tab, so the Sheet always
// matches the store. Uses the READ-ONLY token: the Sheet can never change it.
// Same idea as call_log_sheet.gs (the connector's lookups).
//
// What a row holds: the time, the question as typed (phones and emails were
// masked before saving), which of the site's four questions it was sorted to,
// and the place words the person typed. No name, email or address is saved.
// The list also holds questions from the older site's Ask page (same keys).
//
// Set up once, in the same Google Sheet as the call log:
//   1. Extensions -> Apps Script -> "+" next to Files -> Script. Name it
//      ask_questions_sheet. Paste this file. Save.
//   2. Script properties: none to add if call_log_sheet.gs is already set up
//      (it uses the same KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN).
//   3. Pick syncQuestions in the function list, Run once; allow access when asked.
//   4. Run installQuestionsTrigger once: then it syncs every 5 minutes.

const ASK_LIST = 'chat:questions';
const ASK_TAB = 'Questions';
const ASK_HEAD = ['time', 'question as typed', 'sorted to', 'place typed'];
// Same four questions as web/api/_lib/ask_route.mjs (QUESTIONS).
const ASK_TYPES = {
  A: 'A: How much was spent in my ward, and on what?',
  B: 'B: Who was paid for works in my ward?',
  C: 'C: Which completed works must still be repaired for free?',
  D: 'D: Which works were awarded recently?',
  none: 'none: not one of the four',
};

function syncQuestions() {
  const p = PropertiesService.getScriptProperties();
  const url = p.getProperty('KV_REST_API_URL');
  const token = p.getProperty('KV_REST_API_READ_ONLY_TOKEN');
  if (!url || !token) throw new Error('Add KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN in Script properties.');

  const r = UrlFetchApp.fetch(url, {
    method: 'post',
    contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + token },
    payload: JSON.stringify(['LRANGE', ASK_LIST, '0', '-1']),
    muteHttpExceptions: true,
  });
  if (r.getResponseCode() !== 200) throw new Error('Upstash said ' + r.getResponseCode() + ': ' + r.getContentText());

  const rows = (JSON.parse(r.getContentText()).result || []).map(function (line) {
    const x = JSON.parse(line);
    return [new Date(x.at), askPlain(x.text), ASK_TYPES[x.question] || askPlain(x.question), askPlain(x.place)];
  });

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(ASK_TAB) || ss.insertSheet(ASK_TAB);
  sh.clearContents();
  sh.getRange(1, 1, 1, ASK_HEAD.length).setValues([ASK_HEAD]).setFontWeight('bold');
  sh.setFrozenRows(1);
  if (rows.length) {
    sh.getRange(2, 1, rows.length, ASK_HEAD.length).setValues(rows);
    sh.getRange(2, 1, rows.length, 1).setNumberFormat('yyyy-mm-dd hh:mm:ss');
  }
}

// Public text: a leading ' keeps "=..." from ever being run as a formula.
function askPlain(v) {
  const t = String(v || '');
  return /^[=+\-@]/.test(t) ? "'" + t : t;
}

function installQuestionsTrigger() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'syncQuestions'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('syncQuestions').timeBased().everyMinutes(5).create();
}
