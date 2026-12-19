// Waitlist thank-you email (Apps Script, 16 Dec 2026, Mridhula).
// Runs inside the publicexpenditure2026@gmail.com account, so the email comes from
// that address. Every 5 minutes it reads the waitlist (Upstash hash "waitlist:emails",
// web/api/_lib/pilot_store.mjs, joinWaitlist) and emails each new person once.
// Uses the READ-ONLY token: it can never change the waitlist. It remembers who it
// has emailed in this script's own properties.
//
// Gmail lets a free account send about 100 emails a day. When that runs out, the
// rest wait for the next day's runs. Nothing is lost.
//
// Set up once, signed in as publicexpenditure2026@gmail.com:
//   1. Go to script.google.com -> New project. Name it "PED waitlist email".
//      Paste this file. Save.
//   2. Project Settings (gear) -> Script properties -> add two:
//        KV_REST_API_URL              from Vercel: Storage -> upstash-ped-chat -> .env.local
//        KV_REST_API_READ_ONLY_TOKEN  same place
//   3. Choose ONE for the people already on the waitlist:
//        Run sendWaitlistEmails   -> they get the email too, or
//        Run skipCurrentWaitlist  -> they do not; only people who join from now on do.
//      Allow access when asked (it needs to send email and reach Upstash).
//   4. Run installWaitlistTrigger once: then it checks every 5 minutes.

const WL_HASH = 'waitlist:emails';
const WL_FROM_NAME = 'Public Works Bengaluru';
const WL_SUBJECT = 'Thanks for joining the Public Works Bengaluru waitlist';
const WL_MESSAGE = "Thanks for joining the waitlist. We'll email you when your access is ready.";
const WL_SIGNOFF = ['Thank you,', 'The Public Works Bengaluru team'];
const WL_SITE = 'https://public-expenditure-blr.vercel.app';
// The site's own icon (web/img/favicon-180.png). A PNG: Gmail does not show SVG.
const WL_LOGO = WL_SITE + '/img/favicon-180.png';
// Plain text, for mail apps that do not show pictures.
const WL_BODY = WL_MESSAGE + '\n\n' + WL_SIGNOFF.join('\n');
const WL_HTML =
  '<div style="font-family:Arial,Helvetica,sans-serif;font-size:15px;line-height:1.5;color:#0E0F0F;max-width:480px">' +
  '<img src="' + WL_LOGO + '" width="48" height="48" alt="Public Works Bengaluru" style="display:block;margin:0 0 16px">' +
  '<p style="margin:0 0 16px">' + WL_MESSAGE.replace("'", '&#39;') + '</p>' +
  '<p style="margin:0">' + WL_SIGNOFF.join('<br>') + '</p>' +
  '</div>';

function sendWaitlistEmails() {
  const props = PropertiesService.getScriptProperties();
  const sent = wlSent(props);
  let n = 0;
  for (const email of wlEmails(props)) {
    if (sent[email]) continue;
    if (MailApp.getRemainingDailyQuota() < 1) break;          // the rest go out tomorrow
    if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { sent[email] = 'skipped: not an email'; continue; }
    GmailApp.sendEmail(email, WL_SUBJECT, WL_BODY, { name: WL_FROM_NAME, htmlBody: WL_HTML });
    sent[email] = new Date().toISOString();
    n++;
  }
  props.setProperty('sent', JSON.stringify(sent));
  console.log('Sent ' + n + ' waitlist email(s).');
}

// Marks everyone on the waitlist now as done, without emailing them.
function skipCurrentWaitlist() {
  const props = PropertiesService.getScriptProperties();
  const sent = wlSent(props);
  wlEmails(props).forEach(function (e) { if (!sent[e]) sent[e] = 'skipped: on the list before the email began'; });
  props.setProperty('sent', JSON.stringify(sent));
}

function wlEmails(props) {
  const url = props.getProperty('KV_REST_API_URL');
  const token = props.getProperty('KV_REST_API_READ_ONLY_TOKEN');
  if (!url || !token) throw new Error('Add KV_REST_API_URL and KV_REST_API_READ_ONLY_TOKEN in Script properties.');
  const r = UrlFetchApp.fetch(url, {
    method: 'post',
    contentType: 'application/json',
    headers: { Authorization: 'Bearer ' + token },
    payload: JSON.stringify(['HGETALL', WL_HASH]),
    muteHttpExceptions: true,
  });
  if (r.getResponseCode() !== 200) throw new Error('Upstash said ' + r.getResponseCode() + ': ' + r.getContentText());
  const flat = JSON.parse(r.getContentText()).result || [];
  const rows = [];
  for (let i = 0; i < flat.length; i += 2) rows.push([String(flat[i]).trim().toLowerCase(), String(flat[i + 1])]);
  return rows.sort(function (a, b) { return a[1] < b[1] ? -1 : 1; }).map(function (x) { return x[0]; });  // first come, first emailed
}

function wlSent(props) {
  try { return JSON.parse(props.getProperty('sent') || '{}'); } catch (e) { return {}; }
}

function installWaitlistTrigger() {
  ScriptApp.getProjectTriggers()
    .filter(function (t) { return t.getHandlerFunction() === 'sendWaitlistEmails'; })
    .forEach(function (t) { ScriptApp.deleteTrigger(t); });
  ScriptApp.newTrigger('sendWaitlistEmails').timeBased().everyMinutes(5).create();
}
