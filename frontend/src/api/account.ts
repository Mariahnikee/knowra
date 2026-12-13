import { useMutation, useQueryClient } from '@tanstack/react-query'
import { setCurrentUser, updateCurrentUser, type User } from './auth'
import { apiRequest } from './client'

export function useUpdateProfile() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (body: { name: string }) =>
      apiRequest<User>('/account', { method: 'PATCH', body }),
    onSuccess: (user) => updateCurrentUser(client, user),
  })
}

export function useChangePassword() {
  return useMutation({
    mutationFn: (body: { current_password: string; new_password: string }) =>
      apiRequest<void>('/account/password', { method: 'POST', body }),
  })
}

/** Delete the account. `onDeleted` runs while the page is still shown, so it can leave it. */
export function useDeleteAccount(onDeleted: () => void | Promise<void>) {
  const client = useQueryClient()
  return useMutation({
    mutationFn: (password: string) =>
      apiRequest<void>('/account/delete', { method: 'POST', body: { password } }),
    onSuccess: async () => {
      await onDeleted()
      await setCurrentUser(client, null)
    },
  })
}
