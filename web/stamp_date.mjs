// "Site last updated <date>." on the live site = the day Vercel published it
// (Mridhula, 12 Dec 2026). Vercel runs this on every deploy (web/vercel.json
// "buildCommand"), so each push shows that day's date, Bengaluru time.
// fill_ours.py still writes the data build date; this replaces it at deploy.
// It never stops a deploy: if the line is missing, it only prints a warning.
import { readFileSync, writeFileSync } from 'node:fs';

const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const LINE = /Site last updated \d{1,2} [A-Z][a-z]{2} \d{4}\./g;

export function today(at = new Date()) {
  // Bengaluru is UTC+5:30, with no daylight saving.
  const d = new Date(at.getTime() + 330 * 60 * 1000);
  return `${d.getUTCDate()} ${MON[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
}

export function stamp(html, date) {
  return html.replace(LINE, `Site last updated ${date}.`);
}

const file = new URL('./index.html', import.meta.url);
const html = readFileSync(file, 'utf8');
const n = (html.match(LINE) || []).length;
if (!n) {
  console.warn('stamp_date: "Site last updated" line not found; date left as built.');
} else {
  writeFileSync(file, stamp(html, today()));
  console.log(`stamp_date: ${n} line(s) set to ${today()}.`);
}
