// Pilot ratings, remarks and photos -> Google Sheet (Apps Script, 15 Dec 2026).
// Copies the pilot's history list "pilot:log" (web/api/_lib/pilot_store.mjs) into
// the tab "Pilot", newest first, one row per action. Each run replaces the tab,
// so the Sheet always matches the store (the last 10,000 actions). Uses the
// READ-ONLY token: the Sheet can never change the store.
// Same idea as call_log_sheet.gs and ask_questions_sheet.gs.
//
// What a row holds: time, email, the name the site shows for them, what they
// did, the work, stars, their remark, and for a photo its link and its status
// now. The store keeps only each person's latest remark on a work, so the
// remark text sits on their latest rating of that work; an older rating that
// had a remark says "(replaced later)", or "(removed later)" if the rating was taken back.
//
// Set up once, in the same Google Sheet as the call log:
//   1. Extensions -> Apps Script -> "+" next to Files -> Script. Name it
//      pilot_sheet. Paste this file. Save.
//   2. Script properties: none to add if call_log_sheet.gs is already set up
//      (it uses the same KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN).
//   3. Pick syncPilot in the function list, Run once; allow access when asked.
//   4. Run installPilotTrigger once: then it syncs every 5 minutes.
//
// The tab holds team members' emails. Share the Sheet only with the PED team.

const PILOT_LIST = 'pilot:log';
const PILOT_TAB = 'Pilot';
const PILOT_HEAD = ['time', 'email', 'name shown', 'action', 'work', 'stars', 'remark', 'photo', 'photo status now'];
const PILOT_ACTS = {
  rate: 'rated',
  unrate: 'removed rating',
  photo: 'added photo',
  flag: 'flagged photo',
  approve: 'approved photo',
  remove: 'removed photo (review)',
  'approve-comment': 'approved comment',
  'reject-comment': 'rejected comment',
  delete: 'deleted photo',
  name: 'set name',
  'account deleted': 'deleted account',
};

function syncPilot() {
  const p = PropertiesService.getScriptProperties();
  const url = p.getProperty('KV_REST_API_URL');
  const token = p.getProperty('KV_REST_API_READ_ONLY_TOKEN');
  if (!url || !token) throw new Error('Add KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN in Script properties.');

  const log = pilotRun(url, token, [['LRANGE', PILOT_LIST, '0', '-1']])[0].map(function (line) {
    try { return JSON.parse(line); } catch (e) { return null; }
  }).filter(Boolean);

  // Look up, in one go each: remarks per work, names per email, photo records.
  const jobs = pilotUnique(log.filter(function (x) { return x.act === 'rate' && x.remark; }).map(function (x) { return x.job; }));
  const emails = pilotUnique(log.map(function (x) { return x.email; }));
  const photoIds = pilotUnique(log.map(function (x) { return x.id; }));
  const remarks = pilotZip(jobs, pilotRun(url, token, jobs.map(function (j) { return ['HGETALL', 'pilot:remark:' + j]; })).map(pilotHash));
  const users = pilotZip(emails, pilotRun(url, token, emails.map(function (e) { return ['GET', 'pilot:user:' + e]; })).map(pilotJSON));
  const photos = pilotZip(photoIds, pilotRun(url, token, photoIds.map(function (i) { return ['GET', 'pilot:photo:' + i]; })).map(pilotJSON));

  // The log is newest first: the first rating seen for an email + work is the latest.
  const seen = {};
  const rows = log.map(function (x) {
    let remark = '';
    if (x.act === 'rate' && x.remark) {
      const k = x.email + '|' + x.job;
      if (seen[k]) remark = seen[k] === 'unrate' ? '(removed later)' : '(replaced later)';
      else {
        let note = {};
        try { note = JSON.parse((remarks[x.job] || {})[x.email] || '{}'); } catch (e) { /* keep empty */ }
        remark = note.text || '(removed later)';
      }
    }
    if ((x.act === 'rate' || x.act === 'unrate') && !seen[x.email + '|' + x.job]) seen[x.email + '|' + x.job] = x.act;
    const u = users[x.email] || {};
    const ph = x.id ? photos[x.id] || {} : {};
    return [
      new Date(x.at),
      x.email || '',
      pilotPlain(u.anon ? '(hidden: ' + (u.name || 'no name') + ')' : u.name || ''),
      PILOT_ACTS[x.act] || pilotPlain(x.act),
      pilotPlain(x.job) + (x.of ? ' (comment by ' + x.of + ')' : ''),
      x.n ? Number(x.n) : '',
      pilotPlain(remark),
      ph.url || '',
      x.id ? ph.status || '(not found)' : '',
    ];
  });

  const ss = SpreadsheetApp.getActiveSpreadsheet();
  const sh = ss.getSheetByName(PILOT_TAB) || ss.insertSheet(PILOT_TAB);
  sh.clearContents();
  sh.getRange(1, 1, 1, PILOT_HEAD.length).setValues([PILOT_HEAD]).setFontWeight('bold');
  sh.setFrozenRows(1);
  if (rows.length) {
    sh.getRange(2, 1, rows.length, PILOT_HEAD.length).setValues(rows);
    sh.getRange(2, 1, rows.length, 1).setNumberFormat('yyyy-mm-dd hh:mm:ss');
  }
}

// Sends commands to Upstash in batches (its /pipeline call); returns each result.
function pilotRun(url, token, cmds) {
  const out = [];
  for (let i = 0; i < cmds.length; i += 500) {
    const r = UrlFetchApp.fetch(url.replace(/\/$/, '') + '/pipeline', {
      method: 'post',
      contentType: 'application/json',
      headers: { Authorization: 'Bearer ' + token },
      payload: JSON.stringify(cmds.slice(i, i + 500)),
      muteHttpExceptions: true,
    });
    if (r.getResponseCode() !== 200) throw new Error('Upstash said ' + r.getResponseCode() + ': ' + r.getContentText());
    JSON.parse(r.getContentText()).forEach(function (x) {
      if (x.error) throw new Error('Upstash said: ' + x.error);
      out.push(x.result);
    });
  }
  return out;
}

function pilotUnique(a) {
  const s = {};
  return a.filter(function (v) { if (!v || s[v]) return false; s[v] = true; return true; });
}
function pilotZip(keys, vals) { const o = {}; keys.forEach(function (k, i) { o[k] = vals[i]; }); return o; }
function pilotHash(arr) { const o = {}; for (let i = 0; i < (arr || []).length; i += 2) o[arr[i]] = arr[i + 1]; return o; }
function pilotJSON(v) { try { return v ? JSON.parse(v) : null; } catch (e) { return null; } }
// Text a sheet would read as a formula gets a leading quote.
function pilotPlain(v) { const s = String(v == null ? '' : v); return /^[=+\-@]/.test(s) ? "'" + s : s; }

function installPilotTrigger() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'syncPilot'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('syncPilot').timeBased().everyMinutes(5).create();
}
