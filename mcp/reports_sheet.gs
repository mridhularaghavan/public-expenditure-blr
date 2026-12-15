// "Report an issue" messages -> Google Sheet (Apps Script, 16 Dec 2026).
// Copies the Upstash list "report:issues" (web/api/_lib/pilot_store.mjs, saveReport)
// into the tab "Reports", newest first. Each run replaces the tab, so the Sheet
// always matches the store (the last 10,000 reports). Uses the READ-ONLY token:
// the Sheet can never change the store.
// Same idea as call_log_sheet.gs, ask_questions_sheet.gs and pilot_sheet.gs.
//
// What a row holds: time, the sender's email (reports from 16 Dec 2026 on;
// older ones have none), the work, what is wrong (the form's own choice), the
// message (phones and emails masked before saving) and the page it came from.
//
// Set up once, in the same Google Sheet as the call log:
//   1. Extensions -> Apps Script -> "+" next to Files -> Script. Name it
//      reports_sheet. Paste this file. Save.
//   2. Script properties: none to add if call_log_sheet.gs is already set up
//      (it uses the same KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN).
//   3. Pick syncReports in the function list, Run once; allow access when asked.
//   4. Run installReportsTrigger once: then it syncs every 5 minutes.
//
// The tab holds senders' emails. Share the Sheet only with the PED team.

const REPORT_LIST = 'report:issues';
const REPORT_TAB = 'Reports';
const REPORT_HEAD = ['time', 'email', 'work', 'what is wrong', 'message', 'page'];
// Same words as the form on web/work.html.
const REPORT_KINDS = {
  number: 'A number or date looks wrong',
  place: 'Wrong ward or place',
  contractor: 'Wrong contractor or tender',
  document: 'A document is wrong or missing',
  other: 'Something else',
};

function syncReports() {
  const p = PropertiesService.getScriptProperties();
  const url = p.getProperty('KV_REST_API_URL');
  const token = p.getProperty('KV_REST_API_READ_ONLY_TOKEN');
  if (!url || !token) throw new Error('Add KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN in Script properties.');

  const r = UrlFetchApp.fetch(url, {
    method: 'post',
    contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + token },
    payload: JSON.stringify(['LRANGE', REPORT_LIST, '0', '-1']),
    muteHttpExceptions: true,
  });
  if (r.getResponseCode() !== 200) throw new Error('Upstash said ' + r.getResponseCode() + ': ' + r.getContentText());

  const rows = (JSON.parse(r.getContentText()).result || []).map(function (line) {
    let x;
    try { x = JSON.parse(line); } catch (e) { return null; }
    return [new Date(x.at), reportPlain(x.email), reportPlain(x.job), REPORT_KINDS[x.kind] || reportPlain(x.kind), reportPlain(x.text), reportPlain(x.page)];
  }).filter(Boolean);

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(REPORT_TAB) || ss.insertSheet(REPORT_TAB);
  sh.clearContents();
  sh.getRange(1, 1, 1, REPORT_HEAD.length).setValues([REPORT_HEAD]).setFontWeight('bold');
  sh.setFrozenRows(1);
  if (rows.length) {
    sh.getRange(2, 1, rows.length, REPORT_HEAD.length).setValues(rows);
    sh.getRange(2, 1, rows.length, 1).setNumberFormat('yyyy-mm-dd hh:mm:ss');
  }
}

// Text a sheet would read as a formula gets a leading quote.
function reportPlain(v) { const s = String(v == null ? '' : v); return /^[=+\-@]/.test(s) ? "'" + s : s; }

function installReportsTrigger() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'syncReports'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('syncReports').timeBased().everyMinutes(5).create();
}
