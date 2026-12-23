"use client";

import React, { useCallback, useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { formatCurrency, formatDateTime } from "@/lib/types";

export default function AdminSubscriptionsPage() {
  const [data, setData] = useState<any>({ subscriptions: [], payments: [], payment_events: [] });
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch("/api/admin/subscriptions");
      setData(res);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <PortalShell
      allowedRole="admin"
      pageTitle="Subscriptions"
    >
      <div className="space-y-6">
        <div className="pw-card overflow-hidden">
          <div className="border-b border-slate-100 px-6 py-4">
            <h2 className="text-sm font-bold text-navy">Provider Subscriptions ({data.subscriptions.length})</h2>
          </div>
          {loading ? (
            <div className="p-6 text-sm text-slate-500">Loading...</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-6 py-3">Provider</th>
                    <th className="px-6 py-3">Period</th>
                    <th className="px-6 py-3">Amount</th>
                    <th className="px-6 py-3">Status</th>
                    <th className="px-6 py-3">Quota Reset</th>
                    <th className="px-6 py-3">Updated</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.subscriptions.map((s: any) => (
                    <tr key={s.id}>
                      <td className="px-6 py-3 font-semibold text-navy">
                        <span className="mr-2 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-xs">{s.provider_code}</span>
                        {s.business_name}
                      </td>
                      <td className="px-6 py-3 text-slate-600">{s.period_key}</td>
                      <td className="px-6 py-3 font-medium text-navy">{formatCurrency(s.amount, s.currency)}</td>
                      <td className="px-6 py-3"><StatusBadge status={s.status} /></td>
                      <td className="px-6 py-3 text-xs text-slate-600">{s.quota_reset_applied ? "Applied (1×)" : "No"}</td>
                      <td className="px-6 py-3 text-xs text-slate-500">{formatDateTime(s.updated_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="pw-card overflow-hidden">
            <div className="border-b border-slate-100 px-6 py-4">
              <h2 className="text-sm font-bold text-navy">Payments ({data.payments.length})</h2>
            </div>
            <div className="max-h-96 overflow-y-auto">
              {!data.payments.length ? (
                <p className="p-8 text-center text-xs text-slate-500">No payments created yet.</p>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-2.5">Ref</th>
                      <th className="px-4 py-2.5">Provider</th>
                      <th className="px-4 py-2.5">Status</th>
                      <th className="px-4 py-2.5">Date</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.payments.map((p: any) => (
                      <tr key={p.id}>
                        <td className="px-4 py-2.5 font-mono font-semibold text-navy">{p.payment_ref}</td>
                        <td className="px-4 py-2.5">{p.provider_code}</td>
                        <td className="px-4 py-2.5"><StatusBadge status={p.status} /></td>
                        <td className="px-4 py-2.5 text-slate-500">{formatDateTime(p.created_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>

          <div className="pw-card overflow-hidden">
            <div className="border-b border-slate-100 px-6 py-4">
              <h2 className="text-sm font-bold text-navy">Webhook Events Log ({data.payment_events.length})</h2>
            </div>
            <div className="max-h-96 overflow-y-auto">
              {!data.payment_events.length ? (
                <p className="p-8 text-center text-xs text-slate-500">No webhook events processed yet.</p>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                    <tr>
                      <th className="px-4 py-2.5">Event ID</th>
                      <th className="px-4 py-2.5">Type</th>
                      <th className="px-4 py-2.5">Status</th>
                      <th className="px-4 py-2.5">Quota Reset</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {data.payment_events.map((ev: any) => (
                      <tr key={ev.id}>
                        <td className="px-4 py-2.5 font-mono font-semibold text-navy">{ev.event_id}</td>
                        <td className="px-4 py-2.5 text-slate-600">{ev.event_type}</td>
                        <td className="px-4 py-2.5"><StatusBadge status={ev.status} /></td>
                        <td className="px-4 py-2.5 text-slate-600">{ev.quota_was_reset ? "Yes" : "No"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </div>
        </div>
      </div>
    </PortalShell>
  );
}
