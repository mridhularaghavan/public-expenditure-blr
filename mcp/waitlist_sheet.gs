// "Join the waitlist" emails -> Google Sheet (Apps Script, 19 Dec 2026, Mridhula).
// Copies the Upstash hash "waitlist:emails" (web/api/_lib/pilot_store.mjs, joinWaitlist)
// into the tab "Waitlist", newest first. Each run replaces the tab, so the Sheet
// always matches the store. Uses the READ-ONLY token: the Sheet can never change
// the waitlist. Same idea as reports_sheet.gs.
//
// What a row holds: when the person joined, and their email.
// The thank-you email is a separate script (waitlist_email.gs), in the project
// Gmail account. This one only copies the list.
//
// Set up once, in the same Google Sheet as the call log:
//   1. Extensions -> Apps Script -> "+" next to Files -> Script. Name it
//      waitlist_sheet. Paste this file. Save.
//   2. Script properties: none to add if call_log_sheet.gs is already set up
//      (it uses the same KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN).
//   3. Pick syncWaitlist in the function list, Run once; allow access when asked.
//   4. Run installWaitlistSheetTrigger once: then it syncs every 5 minutes.
//
// The tab holds people's emails. Share the Sheet only with the PED team.

const WLS_HASH = 'waitlist:emails';
const WLS_TAB = 'Waitlist';
const WLS_HEAD = ['joined', 'email'];

function syncWaitlist() {
  const p = PropertiesService.getScriptProperties();
  const url = p.getProperty('KV_REST_API_URL');
  const token = p.getProperty('KV_REST_API_READ_ONLY_TOKEN');
  if (!url || !token) throw new Error('Add KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN in Script properties.');

  const r = UrlFetchApp.fetch(url, {
    method: 'post',
    contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + token },
    payload: JSON.stringify(['HGETALL', WLS_HASH]),
    muteHttpExceptions: true,
  });
  if (r.getResponseCode() !== 200) throw new Error('Upstash said ' + r.getResponseCode() + ': ' + r.getContentText());

  // HGETALL comes back flat: email, time, email, time, ...
  const flat = JSON.parse(r.getContentText()).result || [];
  const rows = [];
  for (let i = 0; i + 1 < flat.length; i += 2) rows.push([String(flat[i + 1]), String(flat[i])]);
  rows.sort(function (a, b) { return a[0] < b[0] ? 1 : a[0] > b[0] ? -1 : 0; });  // newest first

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(WLS_TAB) || ss.insertSheet(WLS_TAB);
  sh.clearContents();
  sh.getRange(1, 1, 1, WLS_HEAD.length).setValues([WLS_HEAD]).setFontWeight('bold');
  sh.setFrozenRows(1);
  if (rows.length) {
    sh.getRange(2, 1, rows.length, WLS_HEAD.length).setValues(rows.map(function (x) {
      const t = new Date(x[0]);
      return [isNaN(t) ? wlsPlain(x[0]) : t, wlsPlain(x[1])];
    }));
    sh.getRange(2, 1, rows.length, 1).setNumberFormat('yyyy-mm-dd hh:mm:ss');
  }
}

// Text a sheet would read as a formula gets a leading quote.
function wlsPlain(v) { const s = String(v == null ? '' : v); return /^[=+\-@]/.test(s) ? "'" + s : s; }

function installWaitlistSheetTrigger() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'syncWaitlist'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('syncWaitlist').timeBased().everyMinutes(5).create();
}
