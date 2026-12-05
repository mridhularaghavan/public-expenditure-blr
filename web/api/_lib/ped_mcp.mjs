// PED connector (MCP): one JSON-RPC message in, one reply out (or null).
// Shared by the web connector (web/api/mcp.mjs) and the local test version
// (mcp/server.mjs).

import { TOOLS, callTool } from './ped_data.mjs';

export const INSTRUCTIONS = [
  'PED: public works paid for by Bengaluru\'s city corporations (bills, works, wards).',
  'Ward totals count a work only where the ward holds more than half of the work\'s old ward.',
  'Works marked "not spending in this ward" are never part of a ward total.',
  'Never add ward totals together to make a larger total; use corporation_works for a corporation.',
  'A work with no tender link is unknown, not proof that there was no tender.',
  'State the date of the latest bill payment, from the "about" field, with any figure.',
].join(' ');

const ok = (id, result) => ({ jsonrpc: '2.0', id, result });
const err = (id, code, message) => ({ jsonrpc: '2.0', id: id ?? null, error: { code, message } });

export function handleMessage(msg) {
  if (!msg || typeof msg !== 'object' || msg.jsonrpc !== '2.0') return err(null, -32600, 'Invalid request');
  const { id, method, params } = msg;
  if (id === undefined) return null;   // a notification: no reply
  if (method === 'initialize') {
    return ok(id, {
      protocolVersion: params?.protocolVersion || '2025-06-18',
      capabilities: { tools: {} },
      serverInfo: { name: 'ped', title: 'Public Works Bengaluru (PED)', version: '0.2.0' },
      instructions: INSTRUCTIONS,
    });
  }
  if (method === 'ping') return ok(id, {});
  if (method === 'tools/list') {
    return ok(id, { tools: TOOLS.map(({ name, description, inputSchema }) => ({ name, description, inputSchema })) });
  }
  if (method === 'tools/call') {
    try {
      const out = callTool(params?.name, params?.arguments);
      return ok(id, { content: [{ type: 'text', text: JSON.stringify(out, null, 1) }], isError: Boolean(out?.error) });
    } catch (e) {
      return ok(id, { content: [{ type: 'text', text: String(e.message) }], isError: true });
    }
  }
  return err(id, -32601, `Method not found: ${method}`);
}
