const { chromium, devices } = require('playwright');
const fs = require('fs');
const BASE = process.argv[2] || 'http://127.0.0.1:8080';
const SHOTS = process.argv[3];
const PAGES = ['index.html','platform.html','methodology.html','about.html','dashboard.html','alerts.html','integration.html','404.html'];
const VIEWS = {
  phone: { ...devices['iPhone 13'] },
  ipad: { ...devices['iPad (gen 7)'] },
  desktop: { viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2 },
};
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
(async () => {
  const browser = await chromium.launch();
  const report = { base: BASE, when: new Date().toISOString(), results: [], links: {}, axe: {}, headers: {} };
  let problems = 0;
  for (const [vname, opts] of Object.entries(VIEWS)) {
    const ctx = await browser.newContext(opts);
    await ctx.addInitScript(() => { window.__csp = []; document.addEventListener('securitypolicyviolation', e => window.__csp.push(e.violatedDirective + ' ' + e.blockedURI)); });
    for (const pg of PAGES) {
      const page = await ctx.newPage();
      const r = { view: vname, page: pg, console: [], failed: [], badStatus: [], csp: [] };
      page.on('console', m => { if (['error', 'warning'].includes(m.type())) r.console.push(m.type() + ': ' + m.text()); });
      page.on('pageerror', e => r.console.push('pageerror: ' + e.message));
      page.on('requestfailed', q => r.failed.push(q.url() + ' ' + (q.failure() || {}).errorText));
      page.on('response', s => { if (s.status() >= 400) r.badStatus.push(s.status() + ' ' + s.url()); });
      const resp = await page.goto(BASE + '/' + pg, { waitUntil: 'networkidle' });
      r.status = resp.status();
      if (pg === 'index.html') report.headers = await resp.allHeaders();
      await page.evaluate(() => document.fonts.ready);
      Object.assign(r, await page.evaluate(() => {
        const cs = el => el ? getComputedStyle(el) : null;
        const imgs = [...document.images];
        return {
          csp: window.__csp,
          title: document.title,
          cssApplied: cs(document.body).backgroundColor === 'rgb(247, 245, 239)',
          fonts: { Fraunces: document.fonts.check('600 32px Fraunces'), Inter: document.fonts.check('400 16px Inter'), PlexArabic: document.fonts.check('500 16px "IBM Plex Sans Arabic"', 'نبض') },
          fontsLoaded: [...document.fonts].filter(f => f.status === 'loaded').map(f => f.family).filter((v, i, a) => a.indexOf(v) === i),
          imagesOk: imgs.every(i => i.complete && i.naturalWidth > 0), images: imgs.length,
          jsRan: document.documentElement.classList.contains('js'),
          overflowX: document.scrollingElement.scrollWidth > window.innerWidth + 1,
          kpiTiles: [...document.querySelectorAll('.kpi-tile')].map(t => t.querySelector('.kpi-label').textContent + ' = ' + t.querySelector('.kpi-value').textContent),
          links: [...document.querySelectorAll('a[href]')].map(a => a.getAttribute('href')),
        };
      }));
      r.status = pg === '404.html' ? r.status : r.status;
      // Mobile menu: open with a tap and with the keyboard
      const toggle = page.locator('.nav-toggle');
      if (await toggle.isVisible()) {
        await toggle.click();
        r.menuTapOpens = await page.locator('#nav-list').isVisible() && (await toggle.getAttribute('aria-expanded')) === 'true';
        await page.keyboard.press('Escape');
        r.menuEscCloses = !(await page.locator('#nav-list').isVisible());
        await toggle.focus(); await page.keyboard.press('Enter');
        r.menuKeyboardOpens = await page.locator('#nav-list').isVisible();
        await page.keyboard.press('Escape');
      } else r.menuDesktopVisible = await page.locator('#nav-list').isVisible();
      if (vname === 'desktop') for (const l of r.links) report.links[l] = true;
      if (SHOTS) { const sp = { path: `${SHOTS}/${pg.replace('.html', '')}-${vname}.jpg`, fullPage: true, type: 'jpeg', quality: 80 };
        try { await page.screenshot(sp); } catch (e) { await page.screenshot({ ...sp, scale: 'css' }); } }
      delete r.links;
      const bad = r.console.length + r.failed.length + r.badStatus.length + r.csp.length + (r.cssApplied ? 0 : 1) + (r.imagesOk ? 0 : 1) + (r.jsRan ? 0 : 1) + (r.overflowX ? 1 : 0)
        + (r.fonts.Fraunces && r.fonts.Inter && r.fonts.PlexArabic ? 0 : 1) + (r.menuTapOpens === false || r.menuKeyboardOpens === false || r.menuEscCloses === false ? 1 : 0);
      r.ok = bad === 0; if (!r.ok) problems++;
      report.results.push(r);
      await page.close();
    }
    await ctx.close();
  }
  // Accessibility (axe-core, WCAG 2.1 A and AA). Separate context that allows the test script to be injected.
  const actx = await browser.newContext({ viewport: { width: 1440, height: 900 }, bypassCSP: true });
  for (const pg of PAGES) {
    const page = await actx.newPage(); await page.goto(BASE + '/' + pg, { waitUntil: 'networkidle' });
    await page.addScriptTag({ content: AXE });
    report.axe[pg] = await page.evaluate(async () => (await axe.run(document, { runOnly: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] })).violations.map(v => ({ id: v.id, impact: v.impact, nodes: v.nodes.length, sample: v.nodes[0].html.slice(0, 140) })));
    await page.close();
  }
  await actx.close();
  // Every internal link and download resolves
  const ctx = await browser.newContext();
  for (const l of Object.keys(report.links)) {
    if (l.startsWith('#') || l.startsWith('http')) { report.links[l] = l.startsWith('#') ? 'anchor' : 'external'; continue; }
    const res = await ctx.request.get(BASE + l.split('#')[0]); report.links[l] = res.status(); if (res.status() !== 200) problems++;
  }
  for (const f of ['/data/kpi_summary.json', '/data/kpi_definitions.json', '/data/alert_rules.json', '/data/data_dictionary.json', '/data/nabdh_settings.json', '/no-such-page']) {
    const res = await ctx.request.get(BASE + f); report.links[f] = res.status();
  }
  const missing = await ctx.request.get(BASE + '/no-such-page');
  report.notFound = { status: missing.status(), branded: (await missing.text()).includes('Page not found') };
  report.problems = problems + Object.values(report.axe).reduce((n, v) => n + (Array.isArray(v) ? v.length : 1), 0);
  console.log(JSON.stringify(report, null, 1));
  await browser.close();
})();
