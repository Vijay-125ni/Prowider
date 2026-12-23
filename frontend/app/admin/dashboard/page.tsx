"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useRealtime } from "@/lib/realtime-context";
import { formatCurrency, formatDateTime } from "@/lib/types";

export default function AdminDashboardPage() {
  const { lastEvent } = useRealtime();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch("/api/admin/dashboard");
      setData(res);
    } catch {
      setData(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (lastEvent) load();
  }, [lastEvent, load]);

  const m = data?.metrics || {};
  const quotaPct = m.quota_limit > 0 ? Math.min(100, Math.round((m.quota_used / m.quota_limit) * 100)) : 0;

  return (
    <PortalShell
      allowedRole="admin"
      pageTitle="Platform Overview"
    >
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Total Enquiries", value: m.total_enquiries ?? 0, sub: `${m.total_assigned_leads ?? 0} total lead assignments` },
            { label: "Allocated Enquiries", value: m.allocated_enquiries ?? 0, sub: "Successfully distributed" },
            { label: "Pending Allocations", value: m.pending_allocations ?? 0, sub: `${m.failed_notifications ?? 0} failed notifications` },
            { label: "Active Providers", value: `${m.active_providers ?? 0} / ${(m.active_providers ?? 0) + (m.inactive_providers ?? 0)}`, sub: `${m.inactive_providers ?? 0} inactive or pending` },
          ].map((stat) => (
            <div key={stat.label} className="pw-card p-5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {stat.label}
              </p>
              <p className="mt-2 text-2xl font-bold text-navy">{loading ? "—" : stat.value}</p>
              <p className="mt-2 text-xs text-slate-500">{stat.sub}</p>
            </div>
          ))}
        </div>

        <div className="grid gap-4 md:grid-cols-3">
          <div className="pw-card p-5">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Monthly Quota Consumption
            </p>
            <div className="mt-2 flex items-baseline justify-between">
              <p className="text-xl font-bold text-navy">
                {m.quota_used ?? 0} / {m.quota_limit ?? 0}
              </p>
              <span className="text-xs font-semibold text-taupe">{quotaPct}% used</span>
            </div>
            <div className="mt-2.5 h-2.5 overflow-hidden rounded-full bg-slate-100">
              <div className="h-full rounded-full bg-charcoal transition-all" style={{ width: `${quotaPct}%` }} />
            </div>
            <p className="mt-2 text-xs text-slate-500">{m.quota_remaining ?? 0} lead slots remaining</p>
          </div>

          <div className="pw-card p-5">
            <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
              Subscriptions & Revenue
            </p>
            <p className="mt-2 text-xl font-bold text-navy">{formatCurrency(m.total_revenue_inr ?? 0)}</p>
            <p className="mt-1 text-xs text-slate-500">
              {m.active_subscriptions ?? 0} active · {m.pending_subscriptions ?? 0} pending payment
            </p>
          </div>

          <div className="pw-card flex flex-col justify-between bg-navy p-5 text-white">
            <div>
              <p className="text-xs font-bold uppercase tracking-wide text-sand">
                Testing Tools
              </p>
              <p className="mt-1.5 text-sm font-semibold">Test 20 simultaneous enquiries and payment webhooks</p>
            </div>
            <Link href="/admin/test-tools" className="mt-3 text-xs font-bold text-sand hover:text-white">
              Open Testing Tools
            </Link>
          </div>
        </div>

        <div className="grid gap-6 lg:grid-cols-3">
          <div className="pw-card p-6 lg:col-span-2">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold text-navy">Provider Quota Utilization</h2>
              <Link href="/admin/providers" className="text-xs font-semibold text-taupe hover:underline">
                Manage providers
              </Link>
            </div>
            <div className="mt-5 space-y-3.5">
              {(data?.provider_distribution || []).map((p: any) => {
                const pct = p.quota_limit > 0 ? Math.min(100, Math.round((p.used_count / p.quota_limit) * 100)) : 0;
                return (
                  <div key={p.id}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="font-semibold text-navy">
                        <span className="mr-2 rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[11px]">{p.provider_code}</span>
                        {p.business_name}
                        {!p.is_active && <span className="ml-2 text-[#7A612E]">(Inactive)</span>}
                      </span>
                      <span className="font-semibold text-slate-600">
                        {p.used_count}/{p.quota_limit} ({p.remaining} left)
                      </span>
                    </div>
                    <div className="h-2 overflow-hidden rounded-full bg-slate-100">
                      <div
                        className={`h-full rounded-full transition-all ${
                          pct >= 100 ? "bg-[#943A33]" : pct >= 80 ? "bg-sand-deep" : "bg-taupe"
                        }`}
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="pw-card p-6">
            <h2 className="text-sm font-bold text-navy">Rotation State</h2>
            <div className="mt-4 space-y-3">
              {(data?.rotations || []).map((r: any) => (
                <div key={r.service_id} className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                  <p className="text-xs font-bold text-navy">{r.service_name}</p>
                  <div className="mt-2 flex items-center justify-between text-xs text-slate-600">
                    <span>Last Optional: <strong className="font-mono text-navy">{r.last_provider_code || "None"}</strong></span>
                    <span>Rounds: <strong className="text-navy">{r.round_count}</strong></span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>

        <div className="pw-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
            <h2 className="text-sm font-bold text-navy">Recent Platform Activity</h2>
            <Link href="/admin/leads" className="text-xs font-semibold text-taupe hover:underline">
              View all leads
            </Link>
          </div>
          {!data?.recent_activity?.length ? (
            <div className="px-6 py-12 text-center text-sm text-slate-500">
              No enquiries yet. Use Customer Portal or Admin → Test Tools to generate traffic.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-6 py-3">Reference</th>
                    <th className="px-6 py-3">Customer</th>
                    <th className="px-6 py-3">Service</th>
                    <th className="px-6 py-3">Status</th>
                    <th className="px-6 py-3">Notes</th>
                    <th className="px-6 py-3">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.recent_activity.map((a: any) => (
                    <tr key={a.id}>
                      <td className="px-6 py-3 font-mono text-xs font-semibold text-navy">{a.reference_code}</td>
                      <td className="px-6 py-3 text-slate-700">{a.customer_name} · {a.city}</td>
                      <td className="px-6 py-3 text-xs font-medium text-taupe">{a.service_name}</td>
                      <td className="px-6 py-3"><StatusBadge status={a.allocation_status} /></td>
                      <td className="max-w-xs truncate px-6 py-3 text-xs text-slate-500">
                        {a.allocation_reason || "Distributed to providers"}
                      </td>
                      <td className="whitespace-nowrap px-6 py-3 text-xs text-slate-500">{formatDateTime(a.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {(m.pending_allocations > 0 || m.failed_notifications > 0) && (
          <div className="rounded-xl border border-[#DFCFAF] bg-[#F6F0E2] p-4 text-sm text-[#5C4821]">
            There are <strong>{m.pending_allocations}</strong> pending allocation(s) and{" "}
            <strong>{m.failed_notifications}</strong> failed notification(s). Visit{" "}
            <Link href="/admin/test-tools" className="font-bold underline">Test Tools</Link> or{" "}
            <Link href="/admin/notifications" className="font-bold underline">Notifications</Link> to retry.
          </div>
        )}
      </div>
    </PortalShell>
  );
}
