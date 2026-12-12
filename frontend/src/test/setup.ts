import '@testing-library/jest-dom/vitest'
import { cleanup } from '@testing-library/react'
import { afterEach, vi } from 'vitest'

// jsdom does not implement scrolling.
window.scrollTo = () => {}

afterEach(() => {
  cleanup()
  // Since Vitest 4, restoreAllMocks only restores spies; module-mock call history needs clearing too.
  vi.clearAllMocks()
  vi.restoreAllMocks()
})
