import { expect, test } from '@playwright/test'

test.describe('Workflow 1: phone search shows the customer history newest first', () => {
  test('dashboard → search phone → customer orders', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible()
    await page.getByLabel('Quick order search').fill('98765 00011')
    await page.getByRole('button', { name: 'Search', exact: true }).click()

    await expect(page).toHaveURL(/\/orders\?q=98765/)
    await expect(page.getByRole('heading', { name: 'Asha R' })).toBeVisible()
    const cards = page.getByTestId('order-card')
    await expect(cards.first()).toBeVisible()
    const ids = await cards.locator('h3').allInnerTexts()
    expect(ids[0]).toBe('DB10233') // packed on 25 Nov, the newest
    expect(ids).toContain('DB10231')

    const times = await cards
      .locator('time')
      .evaluateAll((els) => els.map((e) => new Date(e.getAttribute('datetime')!).getTime()))
    expect(times).toEqual([...times].sort((a, b) => b - a))
  })

  test('AWB search highlights the matched order inside the full history', async ({ page }) => {
    await page.goto('/orders')
    await page.getByLabel('Search by').selectOption('awb')
    await page.getByLabel('Phone, order ID or AWB').fill('dl883201')
    await page.getByRole('button', { name: 'Search', exact: true }).click()
    const matched = page.getByRole('article', { name: 'Order DB10231' })
    await expect(matched.getByText('Matched')).toBeVisible()
    // The whole customer history is shown, not just the AWB's order.
    expect(await page.getByTestId('order-card').count()).toBeGreaterThan(1)
  })

  test('unknown order shows an empty state', async ({ page }) => {
    await page.goto('/orders?q=DB99999')
    await expect(page.getByText('No orders found for order id DB99999.')).toBeVisible()
  })
})

test('Workflow 2: ticket → suggested reply → edit → copy', async ({ page, context }) => {
  await context.grantPermissions(['clipboard-read', 'clipboard-write'])
  await page.goto('/tickets?ticket=T501')
  await expect(page.getByRole('heading', { name: 'Asha R' })).toBeVisible()
  await expect(page.getByText('“where is my order??”')).toBeVisible()
  await expect(page.getByText('2 open tickets').first()).toBeVisible()

  const editor = page.getByLabel('Suggested reply (editable)')
  await expect(editor).toHaveValue(/Your order has been packed and is getting ready for dispatch/)
  await expect(editor).toHaveValue(/DB10233/)

  await editor.fill('Hi Asha, your order DB10233 is packed and ships tomorrow.')
  await expect(page.getByText('Edited')).toBeVisible()
  await page.getByRole('button', { name: 'Copy reply' }).click()
  await expect(page.getByText('Reply copied to clipboard.')).toBeVisible()
  const clipboard = await page.evaluate(() => navigator.clipboard.readText())
  expect(clipboard).toBe('Hi Asha, your order DB10233 is packed and ships tomorrow.')

  await page.getByRole('button', { name: 'Reset to suggestion' }).click()
  await expect(editor).toHaveValue(/getting ready for dispatch/)
})

test('Workflow 2b: selecting a ticket from the list loads its reply', async ({ page }) => {
  await page.goto('/tickets')
  await page.getByTestId('ticket-item').first().click()
  await expect(page).toHaveURL(/ticket=T\d+/)
  await expect(page.getByLabel('Suggested reply (editable)')).not.toHaveValue('')
})

test('Workflow 3: Brew Buddy answers a brewing question with KB sources', async ({ page }) => {
  await page.goto('/brew-buddy')
  await page.getByLabel('Message Brew Buddy').fill('How do I make cold brew at home?')
  await page.getByRole('button', { name: 'Send message' }).click()
  const sources = page.getByRole('list', { name: 'Knowledge base sources' })
  await expect(sources).toContainText('kb-002')
  await expect(page.getByText('Answered from knowledge base')).toBeVisible()

  await page.getByLabel('Message Brew Buddy').fill('where is my order??')
  await page.keyboard.press('Enter')
  await expect(page.getByText('Handed to support · no AI call')).toBeVisible()
})

test('Workflow 4: dashboard delayed shipments → flagged order', async ({ page }) => {
  await page.goto('/')
  await expect(page.getByText('Orders requiring attention')).toBeVisible()
  const first = page.getByTestId('delayed-list').getByRole('link').first()
  await expect(first).toContainText('Delayed')
  const orderId = (await first.locator('p').first().innerText()).trim()
  await first.click()
  await expect(page).toHaveURL(new RegExp(`q=${orderId}`))
  const card = page.getByRole('article', { name: `Order ${orderId}` })
  await expect(card.getByText(/Delayed · ordered \d+ days ago/)).toBeVisible()
  await expect(card.getByText('Shipped')).toBeVisible()
})

test('Delivered orders are never flagged as delayed', async ({ page }) => {
  await page.goto('/orders?q=9876500022')
  const card = page.getByRole('article', { name: 'Order DB10232' })
  await expect(card.getByText('Delivered')).toBeVisible()
  await expect(card.getByText(/Delayed/)).toHaveCount(0)
})
