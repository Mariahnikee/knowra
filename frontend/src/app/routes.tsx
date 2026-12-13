import type { RouteObject } from 'react-router'
import { RequireAuth } from '../components/RequireAuth'
import { SiteLayout } from '../components/SiteLayout'
import { LogInPage, SignUpPage } from '../pages/AuthPages'
import { ConversationPage } from '../pages/ConversationPage'
import { DashboardPage } from '../pages/DashboardPage'
import { DocumentPage } from '../pages/DocumentPage'
import { DocumentsPage } from '../pages/DocumentsPage'
import { ErrorPage } from '../pages/ErrorPage'
import { HistoryPage } from '../pages/HistoryPage'
import { HomePage } from '../pages/HomePage'
import { KnowledgeBasePage } from '../pages/KnowledgeBasePage'
import { KnowledgeBasesPage } from '../pages/KnowledgeBasesPage'
import { NotFoundPage } from '../pages/NotFoundPage'
import { SettingsPage } from '../pages/SettingsPage'

export const routes: RouteObject[] = [
  {
    element: <SiteLayout />,
    errorElement: <ErrorPage />,
    children: [
      { index: true, element: <HomePage /> },
      { path: 'login', element: <LogInPage /> },
      { path: 'signup', element: <SignUpPage /> },
      {
        element: <RequireAuth />,
        children: [
          { path: 'dashboard', element: <DashboardPage /> },
          { path: 'documents', element: <DocumentsPage /> },
          { path: 'history', element: <HistoryPage /> },
          { path: 'settings', element: <SettingsPage /> },
          { path: 'knowledge-bases', element: <KnowledgeBasesPage /> },
          { path: 'knowledge-bases/:kbId', element: <KnowledgeBasePage /> },
          { path: 'conversations/:conversationId', element: <ConversationPage /> },
          { path: 'documents/:documentId', element: <DocumentPage /> },
        ],
      },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
