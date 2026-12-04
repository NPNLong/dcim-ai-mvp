// Optional end-to-end check. Run against the isolated, seeded local lab only.
// Install Playwright and Chromium separately. No screenshots or passwords are logged.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');

async function check() {
  const compose = path.resolve(__dirname, '..', '.local');
  const lab = process.env.DCIM_LAB ||
    (fs.existsSync(path.join(compose, 'demo-password.txt')) ? compose :
      path.join(os.homedir(), '.local/share/dcim-assistant-lab'));
  const password = fs.readFileSync(path.join(lab, 'demo-password.txt'), 'utf8').trim();
  const browser = await chromium.launch({channel: process.env.DCIM_BROWSER || undefined});
  try {
    const page = await browser.newPage({viewport: {width: 1440, height: 1080}});
    page.setDefaultTimeout(125000);
    const base = 'http://127.0.0.1:18080/plugins/dcim-assistant/';
    await page.goto(base);
    await page.locator('[name=username]').fill('demo');
    await page.locator('[name=password]').fill(password);
    await page.getByRole('button', {name: 'Sign In'}).click();
    console.log('Signed in. Opening H01.');
    await page.locator('.dca-map a').filter({hasText:'H01'}).first().click();
    await page.getByText('Maintenance impact', {exact:true}).first().click();
    async function ask(question, keyboard) {
      console.log(question);
      await page.locator('#dca-q').fill(question);
      if (keyboard) await page.locator('#dca-q').press('Control+Enter');
      else await page.locator('.dca-ask button').click();
      await page.locator('.dca-question').filter({hasText:question}).waitFor();
      assert.equal(new URL(page.url()).searchParams.has('q'), false);
      assert.ok(await page.locator('.dca-answer').isVisible());
    }
    await ask('What would be affected if we took H01 offline tonight?', false);
    await ask('What if we took H02 down at the same time?', true);
    assert.deepEqual(await page.locator('.dca-bars strong').allTextContents(),
      ['2 of 3 without an alternate', '1 of 3 without an alternate']);
    await page.locator('.dca-history summary').click();
    assert.equal(await page.locator('.dca-history strong').count(), 1);
    await page.setViewportSize({width:390, height:844});
    assert.ok(await page.locator('.dca-paths').isVisible());
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
    await page.setViewportSize({width:1440, height:1080});
    const follow = page.locator('.dca-prompts button').first();
    const text = (await follow.innerText()).trim();
    console.log('Testing the suggested follow-up', text);
    await follow.click();
    await page.locator('.dca-question').filter({hasText:text}).waitFor();
    assert.equal(await page.locator('.dca-history strong').count(), 2);
    await page.getByText('Start over', {exact:true}).click();
    await page.locator('.dca-question').waitFor({state:'detached'});
    assert.equal(await page.locator('.dca-history').isVisible(), false);
    console.log('Passed device entry, POST, keyboard, comparison, mobile layout, suggestion and reset.');
  } finally { await browser.close(); }
}
check().catch(error => { console.error(error.message); process.exitCode = 1; });
