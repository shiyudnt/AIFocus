import { mkdir } from 'node:fs/promises';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { chromium } from 'playwright-core';

const output = fileURLToPath(new URL('../../artifacts/', import.meta.url));
await mkdir(output, { recursive: true });

const browser = await chromium.launch({
  executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  headless: true,
});

const errors = [];
const desktop = await browser.newPage({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
desktop.on('console', (message) => {
  if (message.type() === 'error') errors.push(message.text());
});
await desktop.goto('http://127.0.0.1:8765', { waitUntil: 'networkidle' });
await desktop.screenshot({ path: join(output, 'focus-desktop.png'), fullPage: true });
const desktopCheck = await desktop.evaluate(() => ({
  title: document.title,
  text: document.body.innerText,
  overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
}));
await desktop.getByRole('button', { name: '设置' }).click();
await desktop.getByText('固定模型，不可修改').waitFor();
await desktop.waitForTimeout(250);
await desktop.screenshot({ path: join(output, 'settings-desktop.png'), fullPage: true });
await desktop.locator('input[aria-label="开启深色模式"]').click();
await desktop.waitForTimeout(250);
await desktop.screenshot({ path: join(output, 'settings-dark-desktop.png'), fullPage: true });
const darkCheck = await desktop.evaluate(() => ({
  background: getComputedStyle(document.body).backgroundColor,
  colorScheme: getComputedStyle(document.documentElement).colorScheme,
}));
await desktop.locator('input[aria-label="开启深色模式"]').click();
await desktop.waitForTimeout(150);

const mobile = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
await mobile.goto('http://127.0.0.1:8765', { waitUntil: 'networkidle' });
await mobile.screenshot({ path: join(output, 'focus-mobile.png'), fullPage: true });
const mobileCheck = await mobile.evaluate(() => ({
  overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
  width: document.documentElement.scrollWidth,
  clientWidth: document.documentElement.clientWidth,
}));

console.log(JSON.stringify({
  title: desktopCheck.title,
  focusPage: desktopCheck.text.includes('专注会话') && desktopCheck.text.includes('连续专注轨道'),
  settingsPage: (await desktop.locator('body').innerText()).includes('DeepSeek API 密钥'),
  darkMode: darkCheck,
  desktopOverflow: desktopCheck.overflow,
  mobileOverflow: mobileCheck.overflow,
  consoleErrors: errors,
}, null, 2));

await browser.close();
