import type { RouteObject } from 'react-router'
import { RequireAuth } from '../components/RequireAuth'
import { SiteLayout } from '../components/SiteLayout'
import { LogInPage, SignUpPage } from '../pages/AuthPages'
import { ConversationPage } from '../pages/ConversationPage'
import { DocumentPage } from '../pages/DocumentPage'
import { ErrorPage } from '../pages/ErrorPage'
import { HomePage } from '../pages/HomePage'
import { KnowledgeBasePage } from '../pages/KnowledgeBasePage'
import { KnowledgeBasesPage } from '../pages/KnowledgeBasesPage'
import { NotFoundPage } from '../pages/NotFoundPage'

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
