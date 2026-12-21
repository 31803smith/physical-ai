import { expect, test } from '@playwright/test';

test('an environment opens on the same bridge and the panes stay accessible', async ({page}) => {
  const errors: string[] = [];
  page.on('pageerror', error => errors.push(error.message));
  const sockets: string[] = [];
  page.on('websocket', socket => sockets.push(new URL(socket.url()).host));
  await page.setViewportSize({width: 1280, height: 720});
  await page.goto('/?environment=open-office');
  await expect(page.locator('.pg-room-canvas')).toHaveAttribute('data-place', 'open-office', {timeout: 90_000});
  expect(sockets).toEqual([new URL(page.url()).host]);
  const say = page.getByLabel('A line for your robot to say');
  await say.scrollIntoViewIfNeeded();
  await expect(say).toBeInViewport({ratio: 0.95});
  await expect(page.getByRole('button', {name: 'Record'})).toBeVisible();
  await page.keyboard.press('Escape');
  await expect(page.locator('#panes')).toBeHidden();
  await page.setViewportSize({width: 390, height: 844});
  await page.getByRole('button', {name: 'Panes'}).click();
  await expect(page.locator('#panes')).toBeVisible();
  await page.mouse.click(365, 420);
  await expect(page.locator('#panes')).toBeHidden();
  expect(errors).toEqual([]);
});

test('an unknown environment neither connects nor substitutes a different scene', async ({page}) => {
  const sockets: string[] = [];
  page.on('websocket', socket => sockets.push(socket.url()));
  await page.goto('/?environment=missing-environment');
  await expect(page.getByRole('alert')).toContainText('does not include');
  await expect(page.locator('canvas')).toHaveCount(0);
  expect(sockets).toEqual([]);
});
