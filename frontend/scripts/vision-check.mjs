import { chromium } from 'playwright-core';

const browser = await chromium.launch({
  executablePath: 'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
  headless: true,
  args: ['--use-fake-device-for-media-stream', '--use-fake-ui-for-media-stream'],
});

const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
const errors = [];
page.on('console', (message) => {
  if (message.type() === 'error' && !message.text().startsWith('INFO: Created TensorFlow Lite')) errors.push(message.text());
});

try {
  await page.goto('http://127.0.0.1:8765', { waitUntil: 'networkidle' });
  await page.getByRole('button', { name: '设置' }).click();
  const toggle = page.locator('input[aria-label="开启视线与动作检测"]');
  if (!(await toggle.isChecked())) await toggle.click();
  await page.getByText(/已检测到面部朝向屏幕|画面中未检测到人脸|检测到视线或头部偏离/).waitFor({ timeout: 30000 });
  const state = await page.evaluate(async () => (await fetch('/api/state')).json());
  console.log(JSON.stringify({
    enabled: state.vision_enabled,
    status: state.vision_status,
    preview: await page.locator('video').isVisible(),
    consoleErrors: errors,
  }, null, 2));
} finally {
  await page.evaluate(async () => {
    await fetch('/api/settings/vision', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled: false }),
    });
  }).catch(() => undefined);
  await browser.close();
}
