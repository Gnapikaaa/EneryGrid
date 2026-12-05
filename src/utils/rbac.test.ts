import { describe, expect, it } from 'vitest';
import { canIngestTelemetry, canManageInfrastructure, canOperateAnalytics, canUpdateMeters, isReadOnlyRole } from './rbac';

describe('two-role access policy', () => {
  it('grants Admin operational access', () => {
    expect(canManageInfrastructure('admin')).toBe(true);
    expect(canUpdateMeters('admin')).toBe(true);
    expect(canIngestTelemetry('admin')).toBe(true);
    expect(canOperateAnalytics('admin')).toBe(true);
    expect(isReadOnlyRole('admin')).toBe(false);
  });

  it('keeps Viewer read-only', () => {
    expect(canManageInfrastructure('viewer')).toBe(false);
    expect(canUpdateMeters('viewer')).toBe(false);
    expect(canIngestTelemetry('viewer')).toBe(false);
    expect(canOperateAnalytics('viewer')).toBe(false);
    expect(isReadOnlyRole('viewer')).toBe(true);
  });
});
