#!/usr/bin/env node
// PED connector (MCP) over stdio, for testing on this Mac.
//   claude mcp add ped -- node /path/to/ped-map/mcp/server.mjs
// No packages needed. Tools and data: mcp/ped_data.mjs.

import { createInterface } from 'node:readline';
import { TOOLS, callTool, load } from './ped_data.mjs';

const INSTRUCTIONS = [
  'PED: public works paid for by Bengaluru\'s city corporations (bills, works, wards).',
  'Ward totals count a work only where the ward holds more than half of the work\'s old ward.',
  'Works marked "not spending in this ward" are never part of a ward total.',
  'Never add ward totals together to make a larger total; use corporation_works for a corporation.',
  'A work with no tender link is unknown, not proof that there was no tender.',
  'State the date the bills run to, from the "about" field, with any figure.',
].join(' ');

const send = (msg) => process.stdout.write(JSON.stringify(msg) + '\n');
const reply = (id, result) => send({ jsonrpc: '2.0', id, result });
const fail = (id, code, message) => send({ jsonrpc: '2.0', id, error: { code, message } });

function handle(msg) {
  const { id, method, params } = msg;
  if (method === 'initialize') {
    return reply(id, {
      protocolVersion: params?.protocolVersion || '2025-06-18',
      capabilities: { tools: {} },
      serverInfo: { name: 'ped', version: '0.1.0' },
      instructions: INSTRUCTIONS,
    });
  }
  if (method === 'ping') return reply(id, {});
  if (method === 'tools/list') {
    return reply(id, { tools: TOOLS.map(({ name, description, inputSchema }) => ({ name, description, inputSchema })) });
  }
  if (method === 'tools/call') {
    try {
      const out = callTool(params.name, params.arguments);
      return reply(id, { content: [{ type: 'text', text: JSON.stringify(out, null, 1) }], isError: Boolean(out?.error) });
    } catch (e) {
      return reply(id, { content: [{ type: 'text', text: String(e.message) }], isError: true });
    }
  }
  if (id !== undefined) fail(id, -32601, `Method not found: ${method}`);
}

load();
createInterface({ input: process.stdin }).on('line', (line) => {
  if (!line.trim()) return;
  let msg;
  try { msg = JSON.parse(line); } catch { return fail(null, -32700, 'Parse error'); }
  handle(msg);
});
