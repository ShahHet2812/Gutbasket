import { Link, Route, Routes } from 'react-router-dom'

import { buttonStyles } from './components/styles'
import { EmptyState } from './components/ui'
import { AppLayout } from './layouts/AppLayout'
import { AnalyticsPage } from './pages/AnalyticsPage'
import { BrewBuddyPage } from './pages/BrewBuddyPage'
import { DashboardPage } from './pages/DashboardPage'
import { OrdersPage } from './pages/OrdersPage'
import { SettingsPage } from './pages/SettingsPage'
import { TicketsPage } from './pages/TicketsPage'

function NotFound() {
  return (
    <>
      <h1 className="sr-only">Page not found</h1>
      <EmptyState
        title="Page not found"
        description={
          <Link to="/" className="font-semibold text-primary underline">
            Back to the dashboard
          </Link>
        }
      />
    </>
  )
}

function SignedOut() {
  return (
    <main id="main" className="grid min-h-screen place-items-center px-4">
      <div className="max-w-md rounded-xl border border-line bg-surface p-6 text-center">
        <h1 className="text-2xl text-espresso">Signed out</h1>
        <p className="mt-2 text-sm text-muted">Reply drafts saved in this browser tab have been cleared.</p>
        <Link to="/" className={buttonStyles('primary', 'mt-4')}>
          Return to the console
        </Link>
      </div>
    </main>
  )
}

export default function App() {
  return (
    <Routes>
      <Route path="signed-out" element={<SignedOut />} />
      <Route element={<AppLayout />}>
        <Route index element={<DashboardPage />} />
        <Route path="orders" element={<OrdersPage />} />
        <Route path="tickets" element={<TicketsPage />} />
        <Route path="brew-buddy" element={<BrewBuddyPage />} />
        <Route path="analytics" element={<AnalyticsPage />} />
        <Route path="settings" element={<SettingsPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}
