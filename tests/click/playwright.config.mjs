// Click check (Mridhula, 19 Dec 2026): opens the site in Chrome and clicks it the way a person does.
//   npm run click-check                                   the site files in web/, on this Mac
//   CLICK_URL=https://public-expenditure-blr.vercel.app npm run click-check    a deployed site
// Uses the Google Chrome installed on this Mac; downloads no browser.
import { defineConfig } from '@playwright/test';

const PORT = 4317;
const LIVE = process.env.CLICK_URL;

export default defineConfig({
  testDir: '.',
  timeout: 120_000,
  expect: { timeout: 8_000 },
  fullyParallel: true,
  workers: 3,
  retries: 0,
  reporter: [['list']],
  outputDir: '../../test-results',
  use: {
    baseURL: LIVE || `http://127.0.0.1:${PORT}`,
    channel: 'chrome',
    headless: true,
    viewport: { width: 1280, height: 900 },
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure',
  },
  webServer: LIVE ? undefined : {
    command: `PORT=${PORT} node tests/click/serve.mjs`,
    cwd: '../..',
    url: `http://127.0.0.1:${PORT}/login`,
    reuseExistingServer: true,
    timeout: 20_000,
  },
});
