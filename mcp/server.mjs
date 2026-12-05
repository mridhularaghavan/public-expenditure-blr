#!/usr/bin/env node
// PED connector (MCP) over stdio, for testing on a Mac with the repo.
//   claude mcp add ped -- node /path/to/ped-map/mcp/server.mjs
// The online connector is web/api/mcp.mjs; both share web/api/_lib/.

import { createInterface } from 'node:readline';
import { load } from '../web/api/_lib/ped_data.mjs';
import { handleMessage } from '../web/api/_lib/ped_mcp.mjs';

load();
createInterface({ input: process.stdin }).on('line', (line) => {
  if (!line.trim()) return;
  let msg;
  try { msg = JSON.parse(line); } catch {
    return process.stdout.write(JSON.stringify({ jsonrpc: '2.0', id: null, error: { code: -32700, message: 'Parse error' } }) + '\n');
  }
  const reply = handleMessage(msg);
  if (reply) process.stdout.write(JSON.stringify(reply) + '\n');
});
