#!/usr/bin/env node
// Print the connector call log (web/api/_lib/call_log.mjs) as CSV, newest first.
//   UPSTASH_REDIS_REST_URL=... UPSTASH_REDIS_REST_TOKEN=... node mcp/read_call_log.mjs > calls.csv
// The keys are in Vercel: live site project -> Settings -> Environment Variables.
// The CSV holds team members' emails. Keep it off git and off the sites.

import { LIST } from '../web/api/_lib/call_log.mjs';

const url = process.env.UPSTASH_REDIS_REST_URL || process.env.KV_REST_API_URL;
const token = process.env.UPSTASH_REDIS_REST_TOKEN || process.env.KV_REST_API_TOKEN;
if (!url || !token) {
  console.error('Set UPSTASH_REDIS_REST_URL and UPSTASH_REDIS_REST_TOKEN first.');
  process.exit(1);
}
const r = await fetch(url, {
  method: 'POST',
  headers: { authorization: `Bearer ${token}`, 'content-type': 'application/json' },
  body: JSON.stringify(['LRANGE', LIST, 0, -1]),
});
if (!r.ok) { console.error(`Store said ${r.status}`); process.exit(1); }
const cell = (v) => `"${String(v ?? '').replace(/"/g, '""')}"`;
console.log('time,email,question,tool,args,error,ms');
for (const line of (await r.json()).result || []) {
  const x = JSON.parse(line);
  const { question = '', ...args } = x.args || {};
  console.log([x.time, x.email, question, x.tool, JSON.stringify(args), x.error, x.ms].map(cell).join(','));
}
