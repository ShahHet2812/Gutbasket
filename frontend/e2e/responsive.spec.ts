import { expect, test } from '@playwright/test'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const VIEWPORTS = [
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
const SHOTS = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '../../docs/screenshots')

for (const vp of VIEWPORTS) {
  test.describe(`${vp.name} ${vp.width}px`, () => {
    test.use({ viewport: { width: vp.width, height: vp.height } })

    for (const p of PAGES) {
      test(`${p.name} has no horizontal overflow`, async ({ page }) => {
        await page.goto(p.url)
        await page.waitForLoadState('networkidle')
        await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
        const overflow = await page.evaluate(
          () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
        )
        expect(overflow).toBeLessThanOrEqual(0)
        if (process.env.SCREENSHOTS && (vp.name === 'desktop' || vp.name === 'mobile')) {
          await page.screenshot({ path: `${SHOTS}/${p.name}-${vp.name}.png`, fullPage: true })
        }
      })
    }
  })
}

test.describe('mobile navigation', () => {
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
  })

  test('order search and reply editor are usable on mobile', async ({ page }) => {
    await page.goto('/orders')
    await page.getByLabel('Phone, order ID or AWB').fill('DB10234')
    await page.getByRole('button', { name: 'Search', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'Meera S' })).toBeVisible()

    await page.goto('/tickets')
    await page.getByTestId('ticket-item').first().click()
    await expect(page.getByLabel('Suggested reply (editable)')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Back to tickets' })).toBeVisible()
    await page.getByRole('button', { name: 'Back to tickets' }).click()
    await expect(page.getByTestId('ticket-item').first()).toBeVisible()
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
