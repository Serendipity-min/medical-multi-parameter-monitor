// 用本机 Chrome 打开分页 HTML，等 Paged.js 排版完成后打印 PDF；可选导出若干页截图用于目检。
// 用法：node print_pdf.js <html> <pdf> [截图目录] [页码列表，如 1,2,5]
const path = require('path');
const puppeteer = require("puppeteer");

(async () => {
  const [, , htmlPath, pdfPath, shotDir, pages] = process.argv;
  const browser = await puppeteer.launch({ executablePath: '/usr/bin/google-chrome', args: ['--no-sandbox', '--disable-gpu', '--allow-file-access-from-files'] });
  const page = await browser.newPage();
  page.on('pageerror', (e) => console.error('pageerror', e.message));
  await page.goto('file://' + path.resolve(htmlPath), { waitUntil: 'load', timeout: 120000 });
  await page.waitForFunction('window.__pagedDone === true', { timeout: 300000 });
  const n = await page.evaluate(() => document.querySelectorAll('.pagedjs_page').length);
  console.log('pages', n);
  if (shotDir && pages) {
    await page.setViewport({ width: 900, height: 1300, deviceScaleFactor: 1 });
    for (const p of pages.split(',').map(Number)) {
      const el = await page.$(`.pagedjs_page:nth-of-type(${p})`);
      if (el) await el.screenshot({ path: path.join(shotDir, `p${String(p).padStart(3, '0')}.png`) });
    }
  }
  await page.pdf({ path: pdfPath, preferCSSPageSize: true, printBackground: true, outline: true, tagged: true, timeout: 300000 });
  await browser.close();
  console.log('pdf written', pdfPath);
})().catch((e) => { console.error(e); process.exit(1); });
