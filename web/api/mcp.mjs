// PED connector (MCP) on the live site: https://public-expenditure-blr.vercel.app/mcp
// (vercel.json sends /mcp here). Streamable HTTP, stateless: each POST carries
// one JSON-RPC message and gets a JSON reply.
//
// Sign-in is checked before this runs: web/middleware.ts lets a request reach
// /mcp or /api/ only with a valid access token for an invited email.

import { handleMessage } from './_lib/ped_mcp.mjs';
import { whoFrom, rowFor, saveRows } from './_lib/call_log.mjs';

// Answer one message and note it in the call log if it is a tool call.
function answer(msg, email, rows) {
  const t0 = Date.now();
  const reply = handleMessage(msg);
  const row = rowFor(msg, reply, email, Date.now() - t0);
  if (row) rows.push(row);
  return reply;
}

function send(res, code, body) {
  res.statusCode = code;
  res.setHeader('cache-control', 'no-store');
  if (body === undefined) return res.end();
  res.setHeader('content-type', 'application/json; charset=utf-8');
  res.end(JSON.stringify(body));
}

async function readJson(req) {
  if (req.body && typeof req.body === 'object') return req.body;
  if (typeof req.body === 'string') return JSON.parse(req.body);
  let raw = '';
  for await (const c of req) { raw += c; if (raw.length > 100000) throw new Error('too long'); }
  return JSON.parse(raw);
}

export default async function handler(req, res) {
  if (req.method === 'GET' || req.method === 'DELETE') return send(res, 405, undefined);
  if (req.method !== 'POST') return send(res, 405, undefined);
  let msg;
  try { msg = await readJson(req); } catch {
    return send(res, 400, { jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } });
  }
  const email = whoFrom(req);
  const rows = [];
  if (Array.isArray(msg)) {
    const out = msg.map((m) => answer(m, email, rows)).filter(Boolean);
    await saveRows(rows);
    return out.length ? send(res, 200, out) : send(res, 202, undefined);
  }
  const reply = answer(msg, email, rows);
  await saveRows(rows);
  return reply ? send(res, 200, reply) : send(res, 202, undefined);
}
