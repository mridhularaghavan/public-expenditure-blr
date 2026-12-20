// Click check: the clicks a person makes on a ward page and the sign-in page.
// Settings and how to run: playwright.config.mjs. Saves nothing anywhere.
//
// On each sample ward:
//   1. the page opens with no script error and shows the ward
//   2. "Ward information" shows the ward's information; "Public expenditure" brings the works back
//   3. Ongoing / Past / Upcoming each become the chosen tab (a tab with 0 works is noted, not failed)
//   4. a work's title opens the work panel; its close button closes it
//   5. a road line on the map opens the work's card; × closes it (wards with no lines are noted)
// On the sign-in page: the waitlist's typo hint, Gmail-only message and thank-you.
//
// Known, not checked here until Mridhula decides (19 Dec 2026): a park or lake dot on the map
// shows a label on hover but opens no card on click; a dot inside a neighbouring ward
// takes you to that ward.
import { test, expect } from '@playwright/test';

const LIVE = !!process.env.CLICK_URL;

// Sample wards: many lines on the map, none, and two with gaps in their profile.
const WARDS = [
  ['north-15', 'Byatarayanapura'],
  ['north-12', 'Thindlu'],
  ['east-35', 'Garudachar Palya'],
  ['south-19', 'New Tavarekere'],
  ['east-49', 'Shivanasamudra'],
  ['west-25', 'Vinayaka Layout'],
];

const note = (what) => test.info().annotations.push({ type: 'note', description: what });

async function openWard(page, key) {
  const errors = [];
  page.on('pageerror', (e) => errors.push(e.message));
  await page.goto(`/#ward-${key}`);
  await page.waitForFunction((k) => {
    try { return window.PEDX().cur.u.toLowerCase() === k; } catch { return false; }
  }, key, { timeout: 60_000 });
  await page.waitForLoadState('load');
  return errors;
}

for (const [key, name] of WARDS) {
  test(`ward ${key} (${name})`, async ({ page }) => {
    const errors = await test.step('page opens', async () => {
      const e = await openWard(page, key);
      await expect(page.locator('#wn')).toContainText(name);
      return e;
    });
    const tab = (t) => page.getByRole('tab', { name: new RegExp('^' + t) });
    const works = page.locator('tr[data-j] a.tn').filter({ visible: true });

    await test.step('Ward information tab, then back', async () => {
      await tab('Ward information').click();
      await expect(page.locator('body')).toHaveClass(/vw-wid/);
      await expect(page.locator('.wi').filter({ visible: true }).first()).toContainText(/\S{3,}/);
      await tab('Public expenditure').click();
      await expect(page.locator('body')).not.toHaveClass(/vw-wid/);
      await expect(page.locator('tr[data-j]').filter({ visible: true }).first()).toBeVisible();
    });

    await test.step('Ongoing, Past and Upcoming tabs', async () => {
      for (const t of ['Ongoing', 'Past', 'Upcoming']) {
        const label = (await tab(t).innerText()).replace(/\s+/g, ' ');
        await tab(t).click();
        if (/^\D*0\D/.test(label)) {   // the tab says it has 0 works
          if ((await tab(t).getAttribute('aria-selected')) !== 'true') note(`${t} tab has 0 works, so the click does nothing`);
          continue;
        }
        await expect(tab(t)).toHaveAttribute('aria-selected', 'true');
      }
    });

    await test.step('a work title opens the work panel, and it closes', async () => {
      let found = false;
      for (const t of ['Past', 'Ongoing', 'Upcoming']) {
        await tab(t).click();
        if (await works.count()) { found = true; break; }
      }
      if (!found) return note('no works listed in this ward');
      const title = works.first();
      const job = await title.locator('xpath=ancestor::tr').getAttribute('data-j');
      await title.click();
      await expect(page.locator('#wpanel'), `work panel for ${job}`).toBeVisible();
      await expect(page.locator('#wpj')).toContainText(job.replace(/^o/, ''));
      await page.locator('#wpx').click();
      await expect(page.locator('#wpanel')).toBeHidden();
    });

    await test.step('a road line on the map opens its card, and × closes it', async () => {
      await tab('Past').click();
      await page.locator('.leaflet-container').scrollIntoViewIfNeeded();
      // Points where the road-lines layer (psR, drawn by psBuild) shows a road's yellow.
      const pts = await page.evaluate(() => {
        const c = window.psR && window.psR._container; if (!c) return [];
        const m = document.querySelector('.leaflet-container').getBoundingClientRect();
        const r = c.getBoundingClientRect(), sx = c.width / r.width, sy = c.height / r.height;
        const x0 = Math.max(m.left + 30, r.left, 0), x1 = Math.min(m.right - 30, r.right, innerWidth);
        const y0 = Math.max(m.top + 60, r.top, 0), y1 = Math.min(m.bottom - 30, r.bottom, innerHeight);
        if (x1 <= x0 || y1 <= y0) return [];
        const d = c.getContext('2d').getImageData((x0 - r.left) * sx, (y0 - r.top) * sy, (x1 - x0) * sx, (y1 - y0) * sy);
        const out = [];
        for (let i = 0; i < d.data.length && out.length < 200; i += 4 * 5) {
          const [R, G, B, A] = [d.data[i], d.data[i + 1], d.data[i + 2], d.data[i + 3]];
          if (A > 200 && R > 220 && G > 190 && B < 80) {
            const px = (i / 4) % d.width, py = Math.floor(i / 4 / d.width);
            out.push([x0 + px / sx, y0 + py / sy]);
          }
        }
        return out;
      });
      if (!pts.length) return note('no road lines drawn on this ward\'s map');
      const card = page.locator('#pcard');
      const step = Math.max(1, Math.floor(pts.length / 6));
      for (let i = 0; i < pts.length; i += step) {
        await page.mouse.click(pts[i][0], pts[i][1]);
        try { await expect(card).toBeVisible({ timeout: 1_500 }); break; } catch { /* try the next point */ }
      }
      await expect(card, 'clicking a road line opens its card').toBeVisible();
      await card.locator('.pcx').click();
      await expect(card).toBeHidden();
    });

    expect(errors, 'script errors on the page').toEqual([]);
  });
}

test('sign-in page waitlist', async ({ page }) => {
  const errors = []; page.on('pageerror', (e) => errors.push(e.message));
  await page.goto('/login');
  const box = page.locator('#wem'), msg = page.locator('#wait .wmsg');
  await expect(box).toBeVisible({ timeout: 20_000 });
  const tries = [
    ['test.ped@gmali.com', 'Check your email. Did you mean test.ped@gmail.com?'],
    ['test.ped@yahoo.com', 'Please use a Gmail address. The pilot works with Gmail accounts only.'],
  ];
  // On this Mac the server saves nothing, so a good address is safe to try. On a deployed site it would be saved.
  if (!LIVE) tries.push(['test.ped@gmail.com', 'Thank you. You are on the waitlist.']);
  for (const [email, want] of tries) {
    await test.step(`waitlist: ${email}`, async () => {
      await box.fill(email);
      await page.getByRole('button', { name: 'Join the waitlist' }).click();
      await expect(msg).toHaveText(want);
    });
  }
  expect(errors, 'script errors on the page').toEqual([]);
});
