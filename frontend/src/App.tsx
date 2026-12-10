import { Link, Route, Routes } from 'react-router-dom'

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
    <EmptyState
      title="Page not found"
      description="That page doesn't exist."
      icon={
        <Link to="/" className="text-sm font-medium text-brew-700">
          Home
        </Link>
      }
    />
  )
}

export default function App() {
  return (
    <Routes>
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
