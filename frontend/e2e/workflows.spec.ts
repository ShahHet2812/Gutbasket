import { expect, test } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

test.describe('Workflow 1: find a customer and their orders', () => {
  test('dashboard quick search → phone → timeline newest first', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('heading', { level: 1, name: 'What needs attention?' })).toBeVisible()
    await page.getByLabel('Quick order search').fill('98765 00011')
    await page.getByRole('button', { name: 'Search', exact: true }).click()

    await expect(page).toHaveURL(/\/orders\?q=98765/)
    await expect(page.getByRole('heading', { name: 'Asha R' })).toBeVisible()
    const cards = page.getByTestId('order-card')
    await expect(cards.first()).toBeVisible()
    const ids = await cards.locator('h3').allInnerTexts()
    expect(ids[0]).toBe('DB10233') // packed on 25 Nov, the newest
    expect(ids).toContain('DB10231')
    await expect(cards.first().getByText('Latest', { exact: true })).toBeVisible()

    const times = await cards
      .locator('time')
      .evaluateAll((els) => els.map((e) => new Date(e.getAttribute('datetime')!).getTime()))
    expect(times).toEqual([...times].sort((a, b) => b - a))
  })

  test('AWB search marks the matched order inside the full history', async ({ page }) => {
    await page.goto('/orders')
    await page.getByLabel('Search by').selectOption('awb')
    await page.getByLabel('Phone, order ID or AWB').fill('dl883201')
    await page.getByRole('button', { name: 'Search', exact: true }).click()
    const matched = page.getByRole('article', { name: 'Order DB10231' })
    await expect(matched.getByText('Matched', { exact: true })).toBeVisible()
    await expect(matched.getByText('Dispatch date unavailable')).toBeVisible()
    await expect(matched.getByText('Estimated delay — verify dispatch')).toBeVisible()
    await expect(matched.getByText(/Delayed · dispatched/)).toHaveCount(0)
    expect(await page.getByTestId('order-card').count()).toBeGreaterThan(1)
  })

  test('unknown order shows an empty state', async ({ page }) => {
    await page.goto('/orders?q=DB99999')
    await expect(page.getByText('No orders found for order id DB99999.')).toBeVisible()
  })
})

test('Workflow 2: ticket → suggested reply → edit → survives reload → copy → reset', async ({
  page,
  context,
}) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  await page.goto('/tickets?ticket=T501')
  await expect(page.getByRole('heading', { name: 'Asha R' })).toBeVisible()
  await expect(page.getByText('“where is my order??”')).toBeVisible()
  await expect(page.getByText('2 open tickets').first()).toBeVisible()
  await expect(page.getByRole('button', { name: /send/i })).toHaveCount(0)

  const editor = page.getByLabel('Suggested reply (editable)')
  await expect(editor).toHaveValue(/Your order has been packed and is getting ready for dispatch/)
  await expect(editor).toHaveValue(/DB10233/)

  const edited = 'Hi Asha, your order DB10233 is packed and ships tomorrow.'
  await editor.fill(edited)
  await expect(page.getByText(/Edited · draft saved/)).toBeVisible()

  await page.reload()
  await expect(editor).toHaveValue(edited)

  await page.getByRole('button', { name: 'Copy reply' }).click()
  await expect(page.getByText('Reply copied to clipboard.')).toBeVisible()
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe(edited)

  await page.getByRole('button', { name: 'Reset to suggestion' }).click()
  await page.getByRole('button', { name: 'Discard edits' }).click()
  await expect(editor).toHaveValue(/getting ready for dispatch/)
})

test('Workflow 2b: drafts are isolated per ticket', async ({ page }) => {
  await page.goto('/tickets')
  const items = page.getByTestId('ticket-item')
  await items.nth(0).click()
  const editor = page.getByLabel('Suggested reply (editable)')
  await expect(editor).not.toHaveValue('')
  await editor.fill('Draft for the first ticket')

  await items.nth(1).click()
  await expect(editor).not.toHaveValue('Draft for the first ticket')
  await expect(items.nth(0)).toContainText('Draft')

  await items.nth(0).click()
  await expect(editor).toHaveValue('Draft for the first ticket')
})

test('Workflow 3: Brew Buddy answers from the KB and hands order questions to support', async ({ page }) => {
  await page.goto('/brew-buddy')
  await expect(page.getByText(/Offline · mock provider/)).toBeVisible()
  const composer = page.getByLabel('Message Brew Buddy')
  await composer.fill('How do I make cold brew at home?')
  await page.getByRole('button', { name: 'Send message' }).click()
  await expect(page.getByText('Answered from knowledge base')).toBeVisible()

  await page.getByText('How this answer was produced').first().click()
  await expect(page.getByRole('list', { name: 'Knowledge base sources' }).first()).toContainText('kb-002')

  await composer.fill('where is my order??')
  await composer.press('Enter')
  await expect(page.getByText('Support instructions · no AI call')).toBeVisible()

  if (process.env.SCREENSHOTS) {
    const dir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../docs/evidence/after')
    // Viewport shots: a full-page capture of a scrolled chat strands the fixed rail and composer mid-image.
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.screenshot({ path: `${dir}/brew-buddy-conversation-1440.png` })
    await page.setViewportSize({ width: 375, height: 812 })
    await page.screenshot({ path: `${dir}/brew-buddy-conversation-375.png` })
  }
})

test('Workflow 4: dashboard delayed queue → flagged order', async ({ page }) => {
  await page.goto('/')
  const first = page.getByTestId('delayed-list').getByRole('link').first()
  await expect(first).toContainText(/Delayed · dispatched \d+ days ago/)
  const orderId = (await first.innerText()).match(/DB\d+/)![0]
  await first.click()
  await expect(page).toHaveURL(new RegExp(`q=${orderId}`))
  const card = page.getByRole('article', { name: `Order ${orderId}` })
  await expect(card.getByText(/Delayed · dispatched \d+ days ago/)).toBeVisible()
  await expect(card.getByText('Shipped', { exact: true })).toBeVisible()
  await expect(card.getByText('Matched', { exact: true })).toBeVisible()
})

test('Dashboard counts equal the totals of the lists they open', async ({ page }) => {
  for (const [label, view] of [
    ['Delayed shipments', 'delayed'],
    ['Dispatch date unavailable', 'dispatch-unknown'],
    ['Shipped without tracking', 'missing-tracking'],
  ]) {
    await page.goto('/')
    const count = (await page.getByTestId(`stat-${label}`).innerText()).replace(/,/g, '')
    await page.getByTestId(`stat-${label}`).click()
    await expect(page).toHaveURL(new RegExp(`view=${view}`))
    if (count === '0') {
      await expect(page.getByTestId('order-card')).toHaveCount(0)
    } else {
      await expect(page.getByText(new RegExp(`Showing \\d+ of ${count} orders`))).toBeVisible()
    }
  }
})

test('Delivered orders are never flagged as delayed', async ({ page }) => {
  await page.goto('/orders?q=9876500022')
  const card = page.getByRole('article', { name: 'Order DB10232' })
  await expect(card.getByText('Delivered', { exact: true })).toBeVisible()
  await expect(card.getByText(/Delayed/)).toHaveCount(0)
})
