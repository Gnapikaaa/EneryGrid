import { UserRole } from '../types/auth';

export function canOperateAnalytics(role: UserRole | string): boolean {
  return role === 'admin';
}

export function canUpdateMeters(role: UserRole | string): boolean {
  return role === 'admin';
}

export function canIngestTelemetry(role: UserRole | string): boolean {
  return role === 'admin';
}

export function canManageInfrastructure(role: UserRole | string): boolean {
  return role === 'admin';
}

export function isReadOnlyRole(role: UserRole | string): boolean {
  return role === 'viewer';
}

export function formatRoleLabel(role: string): string {
  return role
    .split('_')
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(' ');
}
