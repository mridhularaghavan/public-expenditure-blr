"""Connector call log (web/api/_lib/call_log.mjs): one row per tool call,
with the signed-in email; forged tokens give no email; a store failure never
stops the answer."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = r"""
import { sign } from %(mw)s;
import handler from %(fn)s;
process.env.PED_SESSION_SECRET = 'x'.repeat(40);
process.env.UPSTASH_REDIS_REST_URL = 'https://store.test';
process.env.UPSTASH_REDIS_REST_TOKEN = 'tok';
const sent = [];
let storeDown = false;
globalThis.fetch = async (url, init) => {
  if (storeDown) throw new Error('down');
  sent.push({ url, body: JSON.parse(init.body) });
  return new Response('[]');
};
const logged = [];
console.log = (s) => logged.push(s);
const call = async (msg, auth) => {
  const res = { statusCode: 0, headers: {}, body: '', setHeader(k, v) { this.headers[k] = v; }, end(b) { this.body = b || ''; } };
  await handler({ method: 'POST', body: msg, headers: auth ? { authorization: auth } : {} }, res);
  return res;
};
const exp = Math.floor(Date.now() / 1000) + 3600;
const good = 'Bearer ' + await sign(process.env.PED_SESSION_SECRET, 'access', { email: 'asha.ped@gmail.com', exp });
const forged = 'Bearer ' + await sign('y'.repeat(40), 'access', { email: 'evil@x.org', exp });
const out = {};

await call({ jsonrpc: '2.0', id: 1, method: 'tools/list' }, good);
out.listSent = sent.length;

await call({ jsonrpc: '2.0', id: 2, method: 'tools/call', params: { name: 'find_ward', arguments: { query: 'Jayanagar' } } }, good);
out.sent = sent.at(-1);
out.logged = logged.filter((s) => s.startsWith('ped-mcp-call ')).length;

await call({ jsonrpc: '2.0', id: 3, method: 'tools/call', params: { name: 'find_ward', arguments: { query: 'x' } } }, forged);
out.forgedEmail = JSON.parse(sent.at(-1).body[0][2]).email;

storeDown = true;
const r = await call({ jsonrpc: '2.0', id: 4, method: 'tools/call', params: { name: 'find_ward', arguments: { query: 'Jayanagar' } } }, good);
out.downStatus = r.statusCode;
process.stdout.write(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_call_log(tmp_path):
    h = tmp_path / "h.mjs"
    h.write_text(HARNESS % {
        "mw": json.dumps((REPO / "web" / "middleware.ts").as_uri()),
        "fn": json.dumps((REPO / "web" / "api" / "mcp.mjs").as_uri()),
    })
    res = subprocess.run(["node", str(h)],
                         capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["listSent"] == 0                      # only tool calls are logged
    cmds = out["sent"]["body"]
    assert out["sent"]["url"] == "https://store.test/pipeline"
    assert cmds[0][:2] == ["LPUSH", "mcp:calls"]
    assert cmds[1] == ["LTRIM", "mcp:calls", 0, 9999]
    row = json.loads(cmds[0][2])
    assert row["email"] == "asha.ped@gmail.com"
    assert row["tool"] == "find_ward"
    assert row["args"] == {"query": "Jayanagar"}
    assert row["error"] is False
    assert out["logged"] == 1
    assert out["forgedEmail"] is None
    assert out["downStatus"] == 200
