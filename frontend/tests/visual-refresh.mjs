import assert from 'node:assert/strict';
import { chromium } from 'playwright-core';

if (!process.env.TEST_USERNAME || !process.env.TEST_PASSWORD) throw new Error('请设置隔离测试账号 TEST_USERNAME 和 TEST_PASSWORD');
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, headless: true });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
try {
  await page.route('**/api/model-connections', route => {
    if (route.request().method() === 'GET') return route.fulfill({ json: [{ id: 'visual-test', name: '示例连接', protocol: 'openai', base_url: 'https://example.com/v1', credential_configured: false }] });
    return route.fulfill({ status: 422, json: { error: 'invalid' } });
  });
  await page.route('**/api/models', route => route.fulfill({ json: [] }));
  await page.goto(process.env.BASE_URL || 'http://localhost:8080/');
  await page.getByLabel('账号').fill(process.env.TEST_USERNAME);
  await page.getByLabel('密码').fill(process.env.TEST_PASSWORD);
  await page.getByRole('button', { name: '登录', exact: true }).click();
  await page.getByRole('heading', { name: /开始探索/ }).waitFor();
  await page.locator('.sidebar').getByRole('button', { name: '模型' }).click();
  const opener = page.getByRole('button', { name: '添加连接' });
  await opener.click();
  const dialog = page.getByRole('dialog', { name: '添加连接' });
  await dialog.waitFor();
  await dialog.getByLabel('连接名称').fill('待保留内容');
  await dialog.getByLabel('Base URL').fill('https://example.com/v1');
  await dialog.getByRole('button', { name: '保存连接' }).click();
  await dialog.getByRole('alert').getByText('配置无效，请检查填写内容。').waitFor();
  assert.equal(await dialog.getByLabel('连接名称').inputValue(), '待保留内容');
  assert.equal(await dialog.evaluate(element => element.contains(document.activeElement)), true);
  await page.keyboard.press('Escape');
  await dialog.waitFor({ state: 'hidden' });
  assert.equal(await opener.evaluate(element => element === document.activeElement), true);
  await page.getByRole('button', { name: '添加模型' }).click();
  const modelDialog = page.getByRole('dialog', { name: '添加模型' });
  await modelDialog.waitFor();
  await modelDialog.getByLabel('服务端模型标识').fill('example-embedding');
  await modelDialog.getByLabel('显示名称').fill('示例模型');
  await modelDialog.getByLabel('Embedding 维度').fill('1536');
  await page.setViewportSize({ width: 390, height: 844 });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  assert.equal(await modelDialog.evaluate(element => element.scrollWidth <= element.clientWidth), true);
  await modelDialog.getByRole('button', { name: '保存模型' }).scrollIntoViewIfNeeded();
  if (process.env.VISUAL_SCREENSHOT) await page.screenshot({ path: process.env.VISUAL_SCREENSHOT });
  await modelDialog.getByRole('button', { name: '取消' }).click();
  await modelDialog.waitFor({ state: 'hidden' });
  console.log('配置弹窗、错误保留、键盘焦点和窄屏布局验证通过');
} finally {
  await browser.close();
}
