// Log of connector tool calls (6 Dec 2026): one row per tool call.
// Row: time, email of the signed-in person, tool, inputs, error or not, ms.
// The question a person types in Claude never reaches the connector, so it
// cannot be logged here.
//
// Where rows go:
//   - always: one line in the Vercel function logs, starting "ped-mcp-call".
//     Vercel keeps those for a short time only.
//   - if the live site project has Upstash Redis keys (Vercel Marketplace):
//     the Redis list "mcp:calls", newest first, last KEEP rows kept.
//     Read it with: node mcp/read_call_log.mjs > calls.csv
// Logging never stops an answer: any failure here is swallowed.

import { createHmac, timingSafeEqual } from 'node:crypto';

export const LIST = 'mcp:calls';
export const KEEP = 10000;

const env = () => ({
  url: process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL,
  token: process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN,
  secret: process.env.PED_SESSION_SECRET,
});

// The email inside the access token. web/middleware.ts has already checked
// the token; this checks the signature again so a row never names the wrong person.
export function whoFrom(req) {
  try {
    const { secret } = env();
    const auth = String(req.headers?.authorization || '');
    const m = auth.match(/^Bearer\s+([^.\s]+)\.(\S+)$/i);
    if (!secret || !m) return null;
    const [, body, mac] = m;
    const want = createHmac('sha256', secret).update(body).digest('base64url');
    if (mac.length !== want.length || !timingSafeEqual(Buffer.from(mac), Buffer.from(want))) return null;
    const obj = JSON.parse(Buffer.from(body, 'base64url').toString('utf8'));
    return obj.typ === 'access' && obj.exp > Date.now() / 1000 ? String(obj.email || '') || null : null;
  } catch {
    return null;
  }
}

// The row for one JSON-RPC message, or null if it is not a tool call.
export function rowFor(msg, reply, email, ms) {
  if (!msg || msg.method !== 'tools/call') return null;
  return {
    time: new Date().toISOString(),
    email,
    tool: String(msg.params?.name || ''),
    args: msg.params?.arguments ?? {},
    error: Boolean(reply?.error || reply?.result?.isError),
    ms,
  };
}

export async function saveRows(rows) {
  if (!rows.length) return;
  for (const r of rows) console.log('ped-mcp-call ' + JSON.stringify(r));
  const { url, token } = env();
  if (!url || !token) return;
  try {
    const cmds = [['LPUSH', LIST, ...rows.map((r) => JSON.stringify(r))], ['LTRIM', LIST, 0, KEEP - 1]];
    await fetch(`${url.replace(/\/$/, '')}/pipeline`, {
      method: 'POST',
      headers: { authorization: `Bearer ${token}`, 'content-type': 'application/json' },
      body: JSON.stringify(cmds),
    });
  } catch {
    /* never stop an answer for the log */
  }
}
