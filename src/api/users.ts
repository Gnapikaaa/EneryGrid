import { apiClient } from './client';
import { AuthUser, UserAdminUpdateRequest } from '../types/api';
import { UserRole } from '../types/auth';

export interface AdminCreateUserRequest {
  email: string;
  full_name: string;
  password: string;
  role: UserRole;
}

export function createUser(payload: AdminCreateUserRequest): Promise<AuthUser> {
  return apiClient.post<AuthUser>('/users', payload);
}

export function listUsers(signal?: AbortSignal): Promise<AuthUser[]> {
  return apiClient.get<AuthUser[]>('/users', { signal });
}

export function updateUserRoleOrStatus(
  userId: string,
  payload: UserAdminUpdateRequest
): Promise<AuthUser> {
  return apiClient.patch<AuthUser>(`/users/${encodeURIComponent(userId)}`, payload);
}
