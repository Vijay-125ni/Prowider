"use client";

import React, { useCallback, useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";

export default function AdminProvidersPage() {
  const [providers, setProviders] = useState<any[]>([]);
  const [period, setPeriod] = useState("");
  const [loading, setLoading] = useState(true);
  const [editing, setEditing] = useState<any>(null);
  const [editForm, setEditForm] = useState({ business_name: "", city: "", monthly_quota: 10, approval_status: "approved" });
  const [busyId, setBusyId] = useState<string | null>(null);
  const [feedback, setFeedback] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{ providers: any[]; period_key: string }>("/api/admin/providers");
      setProviders(res.providers || []);
      setPeriod(res.period_key || "");
    } catch {
      setProviders([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const patchProvider = async (id: string, body: Record<string, any>, msg: string) => {
    setBusyId(id);
    setFeedback("");
    try {
      await apiFetch(`/api/admin/providers/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      setFeedback(msg);
      await load();
    } catch (e: any) {
      setFeedback(e.message || "Update failed.");
    } finally {
      setBusyId(null);
    }
  };

  const openEdit = (p: any) => {
    setEditing(p);
    setEditForm({
      business_name: p.business_name,
      city: p.city,
      monthly_quota: p.quota?.quota_limit ?? p.monthly_quota ?? 10,
      approval_status: p.approval_status || "approved",
    });
  };

  const saveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    await patchProvider(editing.id, editForm, `Updated ${editForm.business_name}.`);
    setEditing(null);
  };

  return (
    <PortalShell
      allowedRole="admin"
      pageTitle="Provider Management"
      pageSubtitle={`Manage business profiles, approval, activation, quotas, and services (${period})`}
    >
      <div className="space-y-4">
        {feedback && (
          <div className="rounded-lg border border-sand bg-sand-soft px-4 py-2.5 text-sm font-medium text-charcoal">
            {feedback}
          </div>
        )}

        <div className="pw-card overflow-hidden">
          {loading ? (
            <div className="p-8 text-sm text-slate-500">Loading providers...</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3">Provider</th>
                    <th className="px-5 py-3">Services & Role</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Subscription</th>
                    <th className="px-5 py-3">Quota ({period})</th>
                    <th className="px-5 py-3">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {providers.map((p) => (
                    <tr key={p.id} className="align-top hover:bg-slate-50/70">
                      <td className="px-5 py-4">
                        <div className="flex items-center gap-2">
                          <span className="rounded bg-navy px-2 py-0.5 font-mono text-xs font-bold text-white">
                            {p.provider_code}
                          </span>
                          <span className="font-bold text-navy">{p.business_name}</span>
                        </div>
                        <p className="mt-1 text-xs text-slate-500">
                          {p.owner_name} · {p.email} · {p.city}
                        </p>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex flex-wrap gap-1.5">
                          {(p.services || []).map((s: any) => (
                            <span
                              key={s.service_id}
                              className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                                s.is_mandatory
                                  ? "border-sand-deep/60 bg-sand-soft text-charcoal"
                                  : "border-slate-300 bg-slate-100 text-taupe"
                              }`}
                            >
                              {s.service_code}: {s.is_mandatory ? "Mandatory" : "Optional"}
                            </span>
                          ))}
                        </div>
                      </td>
                      <td className="space-y-1 px-5 py-4">
                        <div><StatusBadge status={p.is_active ? "active" : "inactive"} /></div>
                        <div><StatusBadge status={p.approval_status} /></div>
                      </td>
                      <td className="px-5 py-4">
                        <StatusBadge status={p.subscription_status || "none"} />
                      </td>
                      <td className="px-5 py-4">
                        <p className="font-bold text-navy">
                          {p.quota?.used_count ?? 0} / {p.quota?.quota_limit ?? 10}
                        </p>
                        <p className="text-xs text-slate-500">
                          {p.quota?.remaining ?? 0} remaining · {p.total_leads} all-time
                        </p>
                      </td>
                      <td className="px-5 py-4">
                        <div className="flex flex-wrap gap-1.5">
                          <button
                            type="button"
                            onClick={() => openEdit(p)}
                            className="pw-btn-secondary px-2.5 py-1 text-xs"
                          >
                            Edit
                          </button>
                          <button
                            type="button"
                            disabled={busyId === p.id}
                            onClick={() =>
                              patchProvider(
                                p.id,
                                { is_active: !p.is_active, approval_status: !p.is_active ? "approved" : p.approval_status },
                                `${p.provider_code} ${!p.is_active ? "activated" : "deactivated"}.`
                              )
                            }
                            className="pw-btn-secondary px-2.5 py-1 text-xs"
                          >
                            {p.is_active ? "Deactivate" : "Activate"}
                          </button>
                          <button
                            type="button"
                            disabled={busyId === p.id}
                            onClick={() =>
                              patchProvider(
                                p.id,
                                { reset_current_quota_used: true },
                                `Reset ${p.provider_code} used quota for ${period}.`
                              )
                            }
                            className="pw-btn-secondary px-2.5 py-1 text-xs"
                          >
                            Reset Quota
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {editing && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy/50 p-4 backdrop-blur-sm">
            <div className="w-full max-w-md pw-card p-6 shadow-elevated">
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-bold text-navy">Edit {editing.provider_code}</h3>
                <button
                  type="button"
                  onClick={() => setEditing(null)}
                  className="rounded border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                >
                  Close
                </button>
              </div>
              <form onSubmit={saveEdit} className="mt-4 space-y-4">
                <div>
                  <label className="pw-label">Business Name</label>
                  <input
                    className="pw-input"
                    value={editForm.business_name}
                    onChange={(e) => setEditForm({ ...editForm, business_name: e.target.value })}
                    required
                  />
                </div>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="pw-label">City</label>
                    <input
                      className="pw-input"
                      value={editForm.city}
                      onChange={(e) => setEditForm({ ...editForm, city: e.target.value })}
                      required
                    />
                  </div>
                  <div>
                    <label className="pw-label">Monthly Quota</label>
                    <input
                      type="number"
                      min={0}
                      max={500}
                      className="pw-input"
                      value={editForm.monthly_quota}
                      onChange={(e) => setEditForm({ ...editForm, monthly_quota: Number(e.target.value) })}
                      required
                    />
                  </div>
                </div>
                <div>
                  <label className="pw-label">Approval Status</label>
                  <select
                    className="pw-input"
                    value={editForm.approval_status}
                    onChange={(e) => setEditForm({ ...editForm, approval_status: e.target.value })}
                  >
                    <option value="approved">Approved</option>
                    <option value="pending">Pending</option>
                    <option value="rejected">Rejected</option>
                  </select>
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <button type="button" onClick={() => setEditing(null)} className="pw-btn-secondary">
                    Cancel
                  </button>
                  <button type="submit" className="pw-btn-primary">
                    Save Changes
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </PortalShell>
  );
}
