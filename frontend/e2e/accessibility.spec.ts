import AxeBuilder from '@axe-core/playwright'
import { expect, test } from '@playwright/test'

const pages = ['/', '/orders?q=DB10231', '/tickets?ticket=T501', '/brew-buddy', '/analytics', '/settings']
for (const width of [375, 1440]) {
  for (const path of pages) {
    test(`WCAG A and AA at ${width} on ${path}`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 })
      await page.goto(path)
      await page.waitForLoadState('networkidle')
      await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
      const { violations } = await new AxeBuilder({ page })
        .withTags(['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa'])
        .analyze()
      expect(
        violations.map(({ id, nodes }) => ({ id, nodes: nodes.map((n) => [n.target, n.failureSummary]) })),
      ).toEqual([])
    })
  }
}
