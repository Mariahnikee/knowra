import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import { ApiError, apiRequest } from './client'

export interface User {
  id: string
  name: string
  email: string
}

export interface LogInInput {
  email: string
  password: string
}

export interface SignUpInput extends LogInInput {
  name: string
}

const CURRENT_USER = ['current-user'] as const

/** Switch accounts in the cache, dropping everything that belonged to the previous one. */
export async function setCurrentUser(client: QueryClient, user: User | null) {
  await client.cancelQueries()
  client.setQueryData(CURRENT_USER, user)
  client.removeQueries({ predicate: ({ queryKey }) => queryKey[0] !== CURRENT_USER[0] })
}

/** Show a change to the same account. */
export const updateCurrentUser = (client: QueryClient, user: User) =>
  client.setQueryData(CURRENT_USER, user)

/** The logged-in user, or null when nobody is logged in. */
export function useCurrentUser() {
  return useQuery({
    queryKey: CURRENT_USER,
    queryFn: async ({ signal }) => {
      try {
        return await apiRequest<User>('/auth/me', { signal })
      } catch (error) {
        if (error instanceof ApiError && error.status === 401) return null
        throw error
      }
    },
  })
}

function useAuthMutation<Input>(path: string) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: Input) => apiRequest<User>(path, { method: 'POST', body }),
    onSuccess: (user) => setCurrentUser(client, user),
  })
}

export const useLogIn = () => useAuthMutation<LogInInput>('/auth/login')
export const useSignUp = () => useAuthMutation<SignUpInput>('/auth/signup')

export function useLogOut() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: () => apiRequest<void>('/auth/logout', { method: 'POST' }),
    onSuccess: () => setCurrentUser(client, null),
  })
}
