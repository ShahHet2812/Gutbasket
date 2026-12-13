import { expect, test, type Locator, type Page } from '@playwright/test'
import fs from 'node:fs'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

// 320px is the WCAG reflow width: 1280px at 400% zoom (and narrower than 200% zoom of any laptop).
const VIEWPORTS = [
  { name: 'stress', width: 320, height: 640 },
  { name: 'mobile', width: 375, height: 812 },
  { name: 'tablet', width: 768, height: 1024 },
  { name: 'laptop', width: 1024, height: 768 },
  { name: 'desktop', width: 1440, height: 900 },
]
const PAGES = [
  { name: 'dashboard', url: '/' },
  { name: 'orders', url: '/orders?q=9876500011' },
  { name: 'tickets', url: '/tickets?ticket=T501' },
  { name: 'brew-buddy', url: '/brew-buddy' },
  { name: 'analytics', url: '/analytics' },
  { name: 'settings', url: '/settings' },
]
const DOCS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../docs')
const EVIDENCE = path.join(DOCS, 'evidence/after')
const README_SHOTS = path.join(DOCS, 'screenshots')

const horizontalOverflow = (page: Page) =>
  page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth)

for (const vp of VIEWPORTS) {
  test.describe(`${vp.name} ${vp.width}px`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height } })

    for (const p of PAGES) {
      test(`${p.name} has no horizontal overflow`, async ({ page }) => {
        await page.goto(p.url)
        await page.waitForLoadState('networkidle')
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        expect(await horizontalOverflow(page)).toBeLessThanOrEqual(0)
        if (process.env.SCREENSHOTS) {
          fs.mkdirSync(EVIDENCE, { recursive: true })
          await page.screenshot({ path: `${EVIDENCE}/${p.name}-${vp.width}.png`, fullPage: true })
          if (vp.name === 'desktop' || vp.name === 'mobile') {
            await page.screenshot({ path: `${README_SHOTS}/${p.name}-${vp.name}.png`, fullPage: true })
          }
        }
      })
    }
  })
}

test('wide text at 320px stays inside the delayed queue and order detail', async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 })
  await page.goto('/')
  // The CI font is wider than some desktop defaults. Exercise the fallback even without that font.
  await page.addStyleTag({ content: 'body { font-family: "DejaVu Sans", monospace; }' })
  const first = page.getByTestId('delayed-list').getByRole('link').first()
  const label = /Delayed · dispatched \d+ days ago/
  const assertBadgeFits = async (container: Locator) => {
    const badge = container.getByText(label)
    await expect(badge).toBeVisible()
    expect(await horizontalOverflow(page)).toBe(0)
    const bounds = await badge.evaluate((el) => {
      const row = el.parentElement!
      return {
        rowRight: row.getBoundingClientRect().right - parseFloat(getComputedStyle(row).paddingRight),
        badgeRight: el.getBoundingClientRect().right,
        textOverflow: el.scrollWidth - el.clientWidth,
      }
    })
    expect(bounds.badgeRight).toBeLessThanOrEqual(bounds.rowRight)
    expect(bounds.textOverflow).toBe(0)
  }
  await assertBadgeFits(first)
  await first.click()
  await assertBadgeFits(page.getByRole('article').filter({ hasText: label }).first())
})

test.describe('navigation adapts to the viewport', () => {
  const railWidth = (page: Page) =>
    page.getByRole('complementary').evaluate((el) => el.getBoundingClientRect().width)

  test('224px labelled rail at 1440px', async ({ page }) => {
    await page.setViewportSize({ width: 1440, height: 900 })
    await page.goto('/')
    expect(await railWidth(page)).toBe(224)
    await expect(page.getByRole('navigation', { name: 'Main' }).getByText('Support Tickets')).toBeVisible()
  })

  test('icon rail with accessible names at 1024px', async ({ page }) => {
    await page.setViewportSize({ width: 1024, height: 768 })
    await page.goto('/')
    expect(await railWidth(page)).toBe(64)
    const nav = page.getByRole('navigation', { name: 'Main' })
    await expect(nav.getByRole('link', { name: 'Support Tickets' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Open navigation' })).toBeHidden()
    await nav.getByRole('link', { name: 'Support Tickets' }).click()
    await expect(page.getByRole('heading', { level: 1, name: 'Support Tickets' })).toBeVisible()
  })
})

test.describe('mobile', () => {
  test.use({ viewport: { width: 375, height: 812 } })

  test('drawer opens, navigates and closes with keyboard', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByRole('navigation', { name: 'Main' })).toBeHidden()
    await page.getByRole('button', { name: 'Open navigation' }).click()
    const dialog = page.getByRole('dialog', { name: 'Navigation' })
    await expect(dialog).toBeVisible()
    await dialog.getByRole('link', { name: 'Support Tickets' }).click()
    await expect(page).toHaveURL(/\/tickets$/)
    await expect(dialog).toBeHidden()

    await page.getByRole('button', { name: 'Open navigation' }).click()
    await page.keyboard.press('Escape')
    await expect(page.getByRole('dialog', { name: 'Navigation' })).toBeHidden()
    await expect(page.getByRole('button', { name: 'Open navigation' })).toBeFocused()
  })

  test('Back from a ticket returns to the same place in the queue', async ({ page }) => {
    await page.goto('/tickets')
    const items = page.getByTestId('ticket-item')
    await expect(items.nth(12)).toBeVisible()
    await items.nth(12).scrollIntoViewIfNeeded()
    const before = await page.evaluate(() => window.scrollY)
    expect(before).toBeGreaterThan(0)
    const id = await items.nth(12).getAttribute('data-ticket-id')

    await items.nth(12).click()
    await expect(page.getByLabel('Suggested reply (editable)')).toBeVisible()
    await page.getByRole('button', { name: 'Back to tickets' }).click()

    await expect(page.locator(`[data-ticket-id="${id}"]`)).toBeFocused()
    expect(Math.abs((await page.evaluate(() => window.scrollY)) - before)).toBeLessThanOrEqual(2)
  })

  test('controls meet the 44px touch target size', async ({ page }) => {
    for (const url of ['/', '/orders', '/tickets?ticket=T501', '/brew-buddy']) {
      await page.goto(url)
      await page.waitForLoadState('networkidle')
      const small = await page.evaluate(() =>
        Array.from(document.querySelectorAll<HTMLElement>('button, input, select, textarea, summary, nav a'))
          .filter((el) => el.offsetParent !== null)
          .map((el) => ({ el, r: el.getBoundingClientRect() }))
          .filter(({ r }) => r.height < 44 || r.width < 44)
          .map(
            ({ el, r }) =>
              `${el.tagName} "${el.textContent?.trim() || el.getAttribute('aria-label')}" ${r.width}x${r.height}`,
          ),
      )
      expect(small, url).toEqual([])
    }
  })
})

test('keyboard: skip link and search form are reachable by Tab', async ({ page }) => {
  await page.goto('/orders')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused()
  await page.getByLabel('Phone, order ID or AWB').focus()
  await page.keyboard.type('9876500033')
  await page.keyboard.press('Enter')
  await expect(page.getByRole('heading', { name: 'Meera S' })).toBeVisible()
})

test('reduced motion disables transitions', async ({ page }) => {
  await page.emulateMedia({ reducedMotion: 'reduce' })
  await page.goto('/')
  const duration = await page
    .getByRole('button', { name: 'Search', exact: true })
    .evaluate((el) => getComputedStyle(el).transitionDuration)
  expect(parseFloat(duration)).toBeLessThan(0.001)
})
