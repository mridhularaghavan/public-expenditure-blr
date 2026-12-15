"""Moderator queue (Mridhula, 16 Dec 2026). Comments wait for a trusted editor, and
their stars wait with them; a rejected comment takes its stars with it; a trusted
editor's own comment shows at once; a work shows its average only from 3 ratings;
Gemini marks abuse and translates for the moderator, never deciding.
Back end web/api/pilot.mjs, rules web/api/_lib/pilot_store.mjs and remark_check.mjs."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]

HARNESS = r"""
import { sign } from %(mw)s;
import handler from %(fn)s;
const SECRET = 'x'.repeat(40);
Object.assign(process.env, {
  PED_SESSION_SECRET: SECRET, GEMINI_API_KEY_SITE: 'k',
  PED_ALLOWED_EMAILS: 'a@t.org,b@t.org,c@t.org,d@t.org,ed@t.org', PED_TRUSTED_EMAILS: 'ed@t.org',
});
delete process.env.UPSTASH_REDIS_REST_URL; delete process.env.KV_REST_API_URL;
// Gemini stand-in: "idiot" is abuse; Kannada letters get a translation.
let geminiCalls = 0;
globalThis.fetch = async (url, o) => {
  geminiCalls++;
  const t = JSON.parse(o.body).contents[0].parts[0].text;
  const out = { abusive: /idiot/.test(t), reason: /idiot/.test(t) ? 'insult' : '', english: /[ಀ-೿]/.test(t) ? 'The road is bad' : '' };
  return new Response(JSON.stringify({ candidates: [{ content: { parts: [{ text: JSON.stringify(out) }] } }] }));
};
async function call(email, a, { job = '', method = 'GET', body } = {}) {
  const raw = body === undefined ? Buffer.alloc(0) : Buffer.from(JSON.stringify(body));
  const req = { method, url: '/api/pilot?a=' + a + (job ? '&job=' + encodeURIComponent(job) : ''),
    headers: { cookie: 'ped_session=' + await sign(SECRET, 'session', { email, exp: Math.floor(Date.now() / 1000) + 3600 }) },
    async *[Symbol.asyncIterator]() { yield raw; } };
  const res = { statusCode: 0, setHeader() {}, end(b) { this.body = b || ''; } };
  await handler(req, res);
  return [res.statusCode, res.body ? JSON.parse(res.body) : null];
}
const rate = (who, n, text) => call(who, 'rate', { job: J, method: 'POST', body: { n, text } });
const view = async (who) => (await call(who, 'work', { job: J }))[1];
const J = '107-23-000012', out = {};

let d = await view('a@t.org');
out.empty = [d.avg, d.count, d.need, d.reviews.length];
await rate('a@t.org', 4);                                  // stars only: counts at once
await rate('b@t.org', 2, 'Road is broken, idiot contractor');   // waits, with its stars
await rate('c@t.org', 5, 'ರಸ್ತೆ ಕೆಟ್ಟಿದೆ');                    // Kannada is allowed; waits
d = await view('b@t.org');
out.bOwn = [d.avg, d.count, d.mineState, d.reviews.map((r) => [r.n, r.mine, r.state])];
d = await view('d@t.org');
out.dSees = [d.avg, d.count, d.reviews.length];
const [s403] = await call('a@t.org', 'queue');
out.notTrusted = s403;
let [, q] = await call('ed@t.org', 'queue');
out.queue = q.items.map((i) => [i.type, i.email, i.n, i.text, i.check && i.check.abusive, i.check && i.check.english]);
const bKey = q.items.find((i) => i.email === 'b@t.org').key, cKey = q.items.find((i) => i.email === 'c@t.org').key;
out.notTrustedReview = (await call('a@t.org', 'review', { method: 'POST', body: { key: cKey, ok: true } }))[0];
[, q] = await call('ed@t.org', 'review', { method: 'POST', body: { key: cKey, ok: true } });
out.afterApprove = q.items.length;
d = await view('d@t.org');
out.twoCount = [d.avg, d.count, d.reviews.length];
await call('ed@t.org', 'review', { method: 'POST', body: { key: bKey, ok: false } });
out.again = (await call('ed@t.org', 'review', { method: 'POST', body: { key: bKey, ok: false } }))[0];
d = await view('b@t.org');
out.bRejected = [d.count, d.mineState, d.mine];
out.bMe = (await call('b@t.org', 'me'))[1].ratings.map((r) => r.state);
geminiCalls = 0;
await rate('ed@t.org', 3, 'Fine work');                    // trusted editor: shows at once, no check
out.edGemini = geminiCalls;
d = await view('d@t.org');
out.three = [d.avg, d.count, d.reviews.map((r) => [r.n, r.text]).sort()];
await rate('c@t.org', 4, 'ರಸ್ತೆ ಕೆಟ್ಟಿದೆ');                    // same words: stays approved
out.sameWords = (await view('c@t.org')).mineState;
await rate('c@t.org', 4, 'Now even worse');                // new words: waits again
d = await view('d@t.org');
out.newWords = [(await view('c@t.org')).mineState, d.avg, d.count];
await rate('c@t.org', 0);                                  // taking back clears the queue
out.queueAfterTakeBack = (await call('ed@t.org', 'queue'))[1].items.length;
globalThis.fetch = async () => new Response('down', { status: 503 });
await rate('d@t.org', 3, 'Gemini is down today');
out.noCheck = (await call('ed@t.org', 'queue'))[1].items.map((i) => [i.email, i.check]);
console.log(JSON.stringify(out));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="node not installed")
def test_moderation(tmp_path):
    h = tmp_path / "h.mjs"
    web = REPO / "web"
    h.write_text(HARNESS % {
        "mw": json.dumps((web / "middleware.ts").as_uri()),
        "fn": json.dumps((web / "api" / "pilot.mjs").as_uri()),
    }, encoding="utf8")
    res = subprocess.run(["node", str(h)], capture_output=True, text=True)
    assert res.returncode == 0, res.stderr
    o = json.loads(res.stdout.strip().splitlines()[-1])
    assert o["empty"] == [None, 0, 3, 0]                                  # "No ratings yet. Be the first."
    assert o["bOwn"] == [None, 1, "pending", [[2, True, "pending"]]]      # own shows "Pending review"
    assert o["dSees"] == [None, 1, 0]                                     # below 3: no one else's stars
    assert o["notTrusted"] == 403 and o["notTrustedReview"] == 403
    assert o["queue"] == [
        ["comment", "b@t.org", 2, "Road is broken, idiot contractor", True, ""],
        ["comment", "c@t.org", 5, "ರಸ್ತೆ ಕೆಟ್ಟಿದೆ", False, "The road is bad"],
    ]
    assert o["afterApprove"] == 1
    assert o["twoCount"] == [None, 2, 0]                                  # "Rating shows after 3 reviews (2/3)."
    assert o["again"] == 400
    assert o["bRejected"] == [2, "rejected", 2]                           # stars left the count
    assert o["bMe"] == ["rejected"]
    assert o["edGemini"] == 0
    assert o["three"] == [4.0, 3, [[3, "Fine work"], [4, ""], [5, "ರಸ್ತೆ ಕೆಟ್ಟಿದೆ"]]]
    assert o["sameWords"] == "live"
    assert o["newWords"] == ["pending", None, 2]
    assert o["queueAfterTakeBack"] == 0
    assert o["noCheck"] == [["d@t.org", None]]                            # waits; shown as "Not checked"
