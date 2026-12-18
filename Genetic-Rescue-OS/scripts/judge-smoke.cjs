// Run against the local Vite server. See docs/TESTING.md for prerequisites.
const assert = require('node:assert/strict')
const { chromium } = require('playwright-core')

const base = 'http://localhost:5173'
const button = (page, name) => page.getByRole('button', { name, exact: true })
const text = (page, name) => page.getByText(name, { exact: true }).first()
const field = (page, name) => page.locator('input[name="' + name + '"]')

async function smoke() {
  const browser = await chromium.launch({ channel: 'chrome', headless: true })
  const errors = []
  try {
    const guests = await Promise.all([browser.newContext(), browser.newContext()])
    const [a, b] = await Promise.all(guests.map(context => context.newPage()))
    for (const page of [a, b]) {
      page.setDefaultTimeout(7000)
      page.on('pageerror', error => errors.push(error.message))
      page.on('dialog', dialog => dialog.accept())
    }
    await a.route('**/api/health', route => route.abort())
    await a.goto(base)
    await text(a, 'Unavailable').waitFor()
    await a.unroute('**/api/health')
    await button(a, 'Refresh status').click()
    await text(a, 'Connected').waitFor()
    await text(a, 'v0.1.0').waitFor()
    if (process.env.SCREENSHOTS) await a.screenshot({ path: '.local/home.png' })
    await b.goto(base)
    for (const page of [a, b]) {
      await button(page, 'Start Judge Demo').click()
      await field(page, 'name').waitFor()
    }
    const cookies = await Promise.all(guests.map(async ctx =>
      (await ctx.cookies()).find(cookie => cookie.name === 'gro_guest')))
    assert(cookies.every(cookie => cookie.httpOnly && cookie.sameSite === 'Strict'))
    assert.notEqual(cookies[0].value, cookies[1].value)
    await field(a, 'name').fill('Smoke case')
    await field(a, 'speciesA').fill('Species one')
    await button(a, 'Save case').click()
    await text(a, 'Case saved').waitFor()
    await text(a, 'Missing inputs').waitFor()
    const id = await a.evaluate(() => sessionStorage.getItem('gro.selectedCase'))
    assert(id)
    const path = base + '/api/cases/' + id
    const other = b.request
    const { csrfToken } = await (await other.get(base + '/api/auth/session')).json()
    assert.deepEqual(await (await other.get(base + '/api/cases')).json(), [])
    assert.equal((await other.get(path)).status(), 404)
    assert.equal((await other.patch(path, {
      headers: { 'X-CSRF-Token': csrfToken }, data: { name: 'Changed' },
    })).status(), 404)
    await button(a, 'New case').click()
    await a.waitForURL('**/projects/new')
    await field(a, 'name').fill('Second case')
    await button(a, 'Save case').click()
    await text(a, 'Case saved').waitFor()
    await a.getByLabel('Switch case').selectOption(id)
    await a.getByRole('heading', {name:'Smoke case'}).waitFor()
    await a.reload()
    await field(a, 'name').waitFor()
    assert.equal(await field(a, 'name').inputValue(), 'Smoke case')
    assert.equal(await field(a, 'speciesA').inputValue(), 'Species one')
    if (process.env.SCREENSHOTS) await a.screenshot({ path: '.local/setup.png' })
    await field(a, 'livingRelativeB').fill('Species two')
    await field(a, 'focalSpecies').fill('Species one')
    await field(a, 'studyArea').fill('Study region')
    await button(a, 'Save changes').press('Enter')
    await text(a, 'Case saved').waitFor()
    assert.equal((await (await a.request.get(path)).json()).studyArea, 'Study region')
    for (const label of ['Genome', 'Safety', 'Population', 'Habitat', 'Reports']) {
      await a.getByRole('link', { name: label, exact: true }).click()
      await text(a, 'No run').waitFor()
      await a.locator('summary').first().click()
      assert(await a.locator('details').first().evaluate(node => node.open))
    }
    await a.getByRole('link', { name: 'Dashboard' }).click()
    await a.setViewportSize({ width: 375, height: 740 })
    await button(a, 'Open Smoke case').waitFor()
    assert(await a.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    assert(await a.locator('[role=region]').evaluate(node => node.scrollWidth > node.clientWidth))
    await button(a, 'Open Smoke case').click()
    await field(a, 'name').waitFor()
    if (process.env.SCREENSHOTS) await a.screenshot({ path: '.local/mobile.png' })
    assert(await a.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
    const box = await button(a, 'Save changes').boundingBox()
    assert(box.y >= 0 && box.y + box.height <= 740)
    await button(a, 'Log out').click()
    await button(a, 'Start Judge Demo').waitFor()
    assert.equal((await a.request.get(path)).status(), 401)
    assert.equal((await b.request.get(base + '/api/cases')).status(), 200)
    await button(b, 'Log out').click()
    await button(b, 'Start Judge Demo').waitFor()
    assert.deepEqual(errors, [])
    console.log('PASS health retry, two isolated guests, scoped reads/writes, draft, switch, reload, edit, help, mobile and logout')
  } finally {
    await browser.close()
  }
}

smoke().catch(error => { console.error(error); process.exitCode = 1 })
