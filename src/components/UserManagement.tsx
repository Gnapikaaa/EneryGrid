import React, { FormEvent, useEffect, useState } from 'react';
import { createUser, listUsers, updateUserRoleOrStatus } from '../api/users';
import { AuthUser, UserRole } from '../types/auth';
import { formatRoleLabel } from '../utils/rbac';

interface UserManagementProps {
  currentUser: AuthUser;
}

export const UserManagement: React.FC<UserManagementProps> = ({ currentUser }) => {
  const [users, setUsers] = useState<AuthUser[]>([]);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [role, setRole] = useState<UserRole>('viewer');

  const refresh = async () => setUsers(await listUsers());
  useEffect(() => {
    void refresh().catch((cause) => setError(cause instanceof Error ? cause.message : 'Could not load users.'));
  }, []);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setError('');
    try {
      await createUser({ email, full_name: fullName, password, role });
      setEmail('');
      setFullName('');
      setPassword('');
      await refresh();
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not create account.');
    } finally {
      setBusy(false);
    }
  };

  const changeRole = async (target: AuthUser, nextRole: UserRole) => {
    setError('');
    try {
      const updated = await updateUserRoleOrStatus(target.id, { role: nextRole });
      setUsers((items) => items.map((item) => (item.id === updated.id ? updated : item)));
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : 'Could not update account role.');
    }
  };

  return (
    <section className="space-y-6" aria-labelledby="user-management-title">
      <div>
        <h2 id="user-management-title" className="text-lg font-semibold">User access</h2>
        <p className="mt-1 text-sm text-slate-600">Create accounts and assign Admin or read-only Viewer access.</p>
      </div>
      <form onSubmit={submit} className="grid gap-3 rounded-lg border border-slate-200 bg-white p-4 sm:grid-cols-2">
        <label className="text-sm">Full name<input required maxLength={120} value={fullName} onChange={(e) => setFullName(e.target.value)} className="mt-1 w-full rounded border p-2" /></label>
        <label className="text-sm">Email<input required type="email" value={email} onChange={(e) => setEmail(e.target.value)} className="mt-1 w-full rounded border p-2" /></label>
        <label className="text-sm">Initial password<input required type="password" minLength={8} maxLength={128} value={password} onChange={(e) => setPassword(e.target.value)} className="mt-1 w-full rounded border p-2" autoComplete="new-password" /></label>
        <label className="text-sm">Role<select value={role} onChange={(e) => setRole(e.target.value as UserRole)} className="mt-1 w-full rounded border p-2"><option value="viewer">Viewer</option><option value="admin">Admin</option></select></label>
        <p className="text-xs text-slate-500 sm:col-span-2">Share the initial password directly with the account owner using a secure channel.</p>
        <button disabled={busy} className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white disabled:opacity-60 sm:col-span-2">{busy ? 'Creating…' : 'Create account'}</button>
      </form>
      {error && <p role="alert" className="text-sm text-red-700">{error}</p>}
      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="w-full text-left text-sm"><thead className="bg-slate-50 text-slate-600"><tr><th className="p-3">Name</th><th className="p-3">Email</th><th className="p-3">Role</th><th className="p-3">Status</th></tr></thead>
          <tbody>{users.map((account) => <tr key={account.id} className="border-t border-slate-100"><td className="p-3">{account.full_name}</td><td className="p-3">{account.email}</td><td className="p-3"><select aria-label={`Role for ${account.email}`} value={account.role} disabled={account.id === currentUser.id} onChange={(e) => void changeRole(account, e.target.value as UserRole)} className="rounded border p-1"><option value="admin">Admin</option><option value="viewer">Viewer</option></select></td><td className="p-3">{account.is_active ? 'Active' : 'Inactive'}</td></tr>)}</tbody>
        </table>
      </div>
      <p className="text-xs text-slate-500">Current role: {formatRoleLabel(currentUser.role)}. Your own Admin access cannot be removed here.</p>
    </section>
  );
};
