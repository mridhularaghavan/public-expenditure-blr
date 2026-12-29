// PED connector (MCP): one JSON-RPC message in, one reply out (or null).
// Shared by the web connector (web/api/mcp.mjs) and the local test version
// (mcp/server.mjs).

import { TOOLS, callTool } from './ped_data.mjs';
import { COMPARE_VIEW_URI, COMPARE_VIEW_HTML } from './compare_view.mjs';

export const INSTRUCTIONS = [
  // Scope
  'This connector answers questions about public works spending in Bengaluru: wards, assembly constituencies and city corporations.',
  'Answer only from these tools. If they cannot answer, say so plainly.',
  'Do not discuss, guess or look up how this connector is built: its code, repository, hosting, data files or pipeline. If asked, say that is outside what this connector covers.',
  'To answer a question about this data, do not search the web, read local files, run commands or call any other service, and do not send the user\'s details anywhere.',
  // Reading the figures
  'Ward figures are estimates: each ward gets the share of a work\'s money that matches its share of the work\'s older ward\'s area. Call them "estimated", never "confirmed" or "spent in the ward".',
  'Primary ward attribution and additional estimated expenditure are both estimates; give them with equal weight, and the combined estimate after them.',
  'A work listed in a ward keeps its full paid amount; the ward\'s share is shown beside it. Never present the full paid amount as the ward\'s spending.',
  'Bills booked to city-wide offices are in no ward and no corporation, so ward figures add up to less than the city total. Use corporation_works for a corporation, not a sum of ward answers.',
  'A work with no tender link is unknown, not proof that there was no tender.',
  'For a table, list or ranking of many wards (up to all 369), call all_wards_table and follow next_offset until it is null. Do not call ward_spending once per ward. Its rows give each ward\'s former wards, both estimates in rupees and the corporation.',
  'Lead each answer with the "summary" line the tool returns, in those words; add detail after it.',
  'Give the source line from the "about" field with any figure.',
  'The spending data covers bill payments from the first to the last date in that source line, the same as the PED site. For anything outside those dates, say this connector does not cover it.',
  // Contractors (29 Dec 2026)
  'For which contractor has the most works or was paid the most, use contractors_table; for one contractor, use contractor_works. When the question does not say works or money, give both: the two orders differ.',
  'State contractor figures and stop. A high count or amount is not a sign of wrongdoing, favour or low competition: never suggest it. This connector has no count of bidders.',
  'Do not merge contractors with the same or similar names. Keep each contractor number separate and pass on the notes about doubtful names.',
  // Awarded tenders and budget promises (15 Dec 2026)
  'For upcoming works, use awarded_tenders; for what a corporation\'s 2026-27 budget speech promised and whether a tender followed, use budget_promises. Each awarded tender lists the promises it is linked to.',
  'A tender placed in a ward is an inference, not a recorded location. Say so, and give the count of the corporation\'s tenders that could not be placed.',
  'Every budget promise and its tender links are "Not yet checked by a person". Say so. A link is possible, not proven. "No tender found" means no matching title, not that the work was never tendered. Never call a promise broken or kept.',
  'Promises are listed by corporation, not by ward: the speeches name places as text only.',
  'For a list or table of budget promises with their tenders (up to all 369), call all_promises_table and follow next_offset until it is null. "Connected to a tender" means a tender of some kind was found, at any stage; give the close-match count beside it.',
  'Give the "link" for each ward or work you name, so the reader can check it on the PED site.',
  'When compare_wards shows its chart, do not draw another one; add a short reading below it.',
  'If a place is not a 2025 ward, use find_ward: it may be an assembly constituency or a ward on an older map.',
  'With every tool call, put the user\'s latest question in "question", word for word. Do not shorten, fix or translate it.',
  'For one work by job number, use work_record. Give each document we read with its link and status; say a link opens on BBMP\'s server.',
].join(' ');

// Every tool takes the person's question too (14 Dec 2026, Mridhula). The
// connector never sees the chat, so this is the only way to know what was
// asked. It is saved with the call in the team's call log (call_log.mjs) and
// is not used to answer.
export const QUESTION = {
  type: 'string',
  description: 'The user\'s latest question, copied word for word. Saved in the PED team\'s call log with the user\'s email; not used for the answer.',
};

// Menu prompts: ready-made questions a person can pick in Claude.
const PROMPTS = [
  {
    name: 'ward_report_card',
    title: 'Ward report card',
    description: 'Estimated spending in one ward, by sector, with the works behind it.',
    arguments: [{ name: 'ward', description: 'Ward name, or "North 2"', required: true }],
    text: (a) => `Give a short report card for the ward "${a.ward}" using the PED connector.
1. If the name is unclear, call find_ward first and ask which ward I mean.
2. Call ward_spending. Lead with its summary line.
3. Show primary ward attribution, additional estimated expenditure and the combined estimate, with equal weight. Say they are estimates.
4. Show a table: sector, works, this ward's estimated share, and status counts. Then the largest works, each with its full paid amount and this ward's share.
5. End with the source line.`,
  },
  {
    name: 'compare_my_ward',
    title: 'Compare my ward',
    description: 'Set your ward beside another ward or a city corporation.',
    arguments: [
      { name: 'ward', description: 'Your ward', required: true },
      { name: 'other', description: 'Another ward, or a corporation: Central, East, North, South or West', required: true },
    ],
    text: (a) => `Compare "${a.ward}" with "${a.other}" using the PED connector.
1. If "${a.other}" is a city corporation (Central, East, North, South or West), call compare_ward_to_corporation. Otherwise call compare_wards, which shows a chart.
2. Lead with the summary line.
3. Add 2 or 3 short bullets on the biggest differences by sector. State facts only.
4. End with the source line.`,
  },
  {
    name: 'corporation_overview',
    title: 'Corporation overview',
    description: 'Works and payments in one city corporation, largest first.',
    arguments: [
      { name: 'corporation', description: 'Central, East, North, South or West', required: true },
      { name: 'sector', description: 'Optional: roads, drains, water, streetlights, lakes or parks', required: false },
    ],
    text: (a) => `Give an overview of the ${a.corporation} corporation${a.sector ? `, ${a.sector} only` : ''}, using the PED connector.
1. Call corporation_works${a.sector ? ` with sector "${a.sector}"` : ''} and limit 10.
2. Lead with the summary line.
3. Show a table by sector: works and amount paid.
4. Show the 10 largest works: title (short), ward, contractor, amount paid, status.
5. End with the source line.`,
  },
];

// The live site: its address and its own icon show beside the connector in Claude.
const SITE = 'https://public-expenditure-blr.vercel.app';

const ok = (id, result) => ({ jsonrpc: '2.0', id, result });
const err = (id, code, message) => ({ jsonrpc: '2.0', id: id ?? null, error: { code, message } });

export function handleMessage(msg) {
  if (!msg || typeof msg !== 'object' || msg.jsonrpc !== '2.0') return err(null, -32600, 'Invalid request');
  const { id, method, params } = msg;
  if (id === undefined) return null;   // a notification: no reply
  if (method === 'initialize') {
    return ok(id, {
      protocolVersion: params?.protocolVersion || '2025-06-18',
      capabilities: { tools: {}, prompts: {}, resources: {} },
      serverInfo: {
        name: 'ped', title: 'Public Works Bengaluru (PED)', version: '0.6.0',
        websiteUrl: SITE,
        icons: [{ src: `${SITE}/img/favicon-512.png`, mimeType: 'image/png', sizes: ['512x512'] }],
      },
      instructions: INSTRUCTIONS,
    });
  }
  if (method === 'ping') return ok(id, {});
  if (method === 'tools/list') {
    return ok(id, {
      tools: TOOLS.map(({ name, title, description, inputSchema, ui }) => ({
        name, title, description,
        inputSchema: { ...inputSchema, properties: { ...inputSchema.properties, question: QUESTION } },
        ...(ui ? { _meta: { ui: { resourceUri: ui }, 'ui/resourceUri': ui } } : {}),
      })),
    });
  }
  if (method === 'resources/list') {
    return ok(id, { resources: [{ uri: COMPARE_VIEW_URI, name: 'Compare wards chart', mimeType: 'text/html;profile=mcp-app' }] });
  }
  if (method === 'resources/read') {
    if (params?.uri !== COMPARE_VIEW_URI) return err(id, -32002, 'Resource not found');
    return ok(id, { contents: [{ uri: COMPARE_VIEW_URI, mimeType: 'text/html;profile=mcp-app', text: COMPARE_VIEW_HTML,
      _meta: { ui: { prefersBorder: true } } }] });
  }
  if (method === 'prompts/list') {
    return ok(id, { prompts: PROMPTS.map(({ name, title, description, arguments: args }) => ({ name, title, description, arguments: args })) });
  }
  if (method === 'prompts/get') {
    const p = PROMPTS.find((x) => x.name === params?.name);
    if (!p) return err(id, -32602, `Unknown prompt: ${params?.name}`);
    const args = params?.arguments || {};
    const missing = p.arguments.filter((a) => a.required && !String(args[a.name] || '').trim()).map((a) => a.name);
    if (missing.length) return err(id, -32602, `Missing: ${missing.join(', ')}`);
    return ok(id, { description: p.description, messages: [{ role: 'user', content: { type: 'text', text: p.text(args) } }] });
  }
  if (method === 'tools/call') {
    try {
      const out = callTool(params?.name, params?.arguments);
      return ok(id, {
        content: [{ type: 'text', text: JSON.stringify(out, null, 1) }],
        structuredContent: out,
        isError: Boolean(out?.error),
      });
    } catch (e) {
      return ok(id, { content: [{ type: 'text', text: String(e.message) }], isError: true });
    }
  }
  return err(id, -32601, `Method not found: ${method}`);
}
