import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

if (!process.env.TEST_USERNAME || !process.env.TEST_PASSWORD) throw new Error('请设置隔离测试账号 TEST_USERNAME 和 TEST_PASSWORD');
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
const page = await context.newPage();
const url = process.env.BASE_URL || 'http://localhost:8080/';
async function contrastOnWhite(locator) {
  return locator.evaluate(element => {
    const channels = getComputedStyle(element).color.match(/\d+/g).slice(0, 3).map(Number);
    const linear = channels.map(value => { const c = value / 255; return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
    const luminance = linear[0] * 0.2126 + linear[1] * 0.7152 + linear[2] * 0.0722;
    return 1.05 / (luminance + 0.05);
  });
}
try {
  await page.route('**/api/model-connections', route => route.fulfill({ json: [{ id: 'theme-test', name: '示例连接', protocol: 'openai', base_url: 'https://example.com/v1', credential_configured: false }] }));
  await page.route('**/api/models', route => route.fulfill({ json: [] }));
  await page.goto(url);
  await page.getByLabel('账号').waitFor();
  assert.notEqual(await page.locator('html').getAttribute('data-theme'), 'light');
  await page.getByRole('button', { name: '切换到白天模式' }).click();
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'light');
  assert.equal(await page.evaluate(() => localStorage.getItem('deepagenix-theme')), 'light');
  assert.equal(await page.locator('meta[name="theme-color"]').getAttribute('content'), '#f3f5fc');
  assert.ok(await contrastOnWhite(page.locator('.login-form p')) >= 4.5);
  assert.ok(await contrastOnWhite(page.locator('.login-theme .theme-toggle')) >= 4.5);
  if (process.env.THEME_SCREENSHOT_PREFIX) await page.screenshot({ path: `${process.env.THEME_SCREENSHOT_PREFIX}-login.png` });
  await page.reload();
  await page.getByRole('button', { name: '切换到夜间模式' }).waitFor();
  assert.equal(await page.locator('html').getAttribute('data-theme'), 'light');
  await page.getByLabel('账号').fill(process.env.TEST_USERNAME);
  await page.getByLabel('密码').fill(process.env.TEST_PASSWORD);
  await page.getByRole('button', { name: '登录', exact: true }).click();
  await page.getByRole('heading', { name: /开始探索/ }).waitFor();
  await page.getByRole('button', { name: '切换到夜间模式' }).waitFor();
  if (process.env.THEME_SCREENSHOT_PREFIX) await page.screenshot({ path: `${process.env.THEME_SCREENSHOT_PREFIX}-home.png` });
  await page.locator('.sidebar').getByRole('button', { name: '模型' }).click();
  await page.getByRole('heading', { name: '模型', exact: true }).waitFor();
  if (process.env.THEME_SCREENSHOT_PREFIX) await page.screenshot({ path: `${process.env.THEME_SCREENSHOT_PREFIX}-models.png`, fullPage: true });
  await page.getByRole('button', { name: '添加连接' }).click();
  const dialog = page.getByRole('dialog', { name: '添加连接' });
  await dialog.waitFor();
  assert.equal(await dialog.evaluate(element => getComputedStyle(element).backgroundColor), 'rgb(255, 255, 255)');
  assert.ok(await contrastOnWhite(dialog.locator('.field-hint').first()) >= 4.5);
  if (process.env.THEME_SCREENSHOT_PREFIX) await page.screenshot({ path: `${process.env.THEME_SCREENSHOT_PREFIX}-dialog.png` });
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  assert.equal(await dialog.evaluate(element => element.scrollWidth <= element.clientWidth), true);
  if (process.env.THEME_SCREENSHOT_PREFIX) await page.screenshot({ path: `${process.env.THEME_SCREENSHOT_PREFIX}-mobile.png` });
  await dialog.getByRole('button', { name: '取消' }).click();
  const second = await context.newPage();
  await second.goto(url);
  await second.getByRole('button', { name: '切换到夜间模式' }).waitFor();
  await second.getByRole('button', { name: '切换到夜间模式' }).click();
  await page.waitForFunction(() => document.documentElement.dataset.theme === 'dark');
  assert.equal(await second.locator('html').getAttribute('data-theme'), 'dark');
  await second.reload();
  await second.getByRole('button', { name: '切换到白天模式' }).waitFor();
  const blocked = await browser.newContext();
  try {
    await blocked.addInitScript(() => Object.defineProperty(window, 'localStorage', { get() { throw new Error('Storage blocked'); } }));
    const blockedPage = await blocked.newPage();
    await blockedPage.goto(url);
    await blockedPage.getByRole('button', { name: '切换到白天模式' }).click();
    assert.equal(await blockedPage.locator('html').getAttribute('data-theme'), 'light');
    await blockedPage.getByRole('button', { name: '切换到夜间模式' }).click();
    assert.equal(await blockedPage.locator('html').getAttribute('data-theme'), 'dark');
  } finally { await blocked.close(); }
  console.log('主题切换、持久化、跨标签页、存储异常和窄屏验证通过');
} finally {
  await browser.close();
}
