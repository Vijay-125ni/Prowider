"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useRealtime } from "@/lib/realtime-context";
import { formatDateTime } from "@/lib/types";

export default function ProviderDashboardPage() {
  const { lastEvent } = useRealtime();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch("/api/providers/me");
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
    if (
      lastEvent &&
      ["lead_assigned", "quota_updated", "subscription_activated", "notification_created"].includes(
        lastEvent.type
      )
    ) {
      load();
    }
  }, [lastEvent, load]);

  const profile = data?.profile;
  const quota = data?.quota || { used_count: 0, quota_limit: 10, remaining: 10, period_key: "" };
  const pct = quota.quota_limit > 0 ? Math.min(100, Math.round((quota.used_count / quota.quota_limit) * 100)) : 0;

  return (
    <PortalShell
      allowedRole="provider"
      pageTitle={profile?.business_name || "Provider Dashboard"}
      pageSubtitle={
        profile
          ? `${profile.provider_code} · ${profile.city} · Period ${data?.period_key}`
          : "Your leads, monthly limits, and subscription status."
      }
    >
      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[1, 2, 3, 4].map((i) => (
            <div key={i} className="pw-card h-28 animate-pulse bg-slate-100" />
          ))}
        </div>
      ) : (
        <div className="space-y-6">
          {profile && (!profile.is_active || profile.approval_status !== "approved") && (
            <div className="rounded-xl border border-[#DFCFAF] bg-[#F6F0E2] p-4 text-sm text-[#5C4821]">
              <p className="font-bold">Account is not currently receiving new leads</p>
              <p className="mt-0.5 text-xs">
                Approval status: <strong>{profile.approval_status}</strong> · Active:{" "}
                <strong>{profile.is_active ? "Yes" : "No"}</strong>. Complete your plan payment
                and wait for admin approval.
              </p>
            </div>
          )}

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="pw-card p-5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Subscription Status
              </p>
              <div className="mt-2.5">
                <StatusBadge status={data?.subscription?.status || "none"} />
              </div>
              <p className="mt-2 text-xs text-slate-500">Period {data?.period_key}</p>
            </div>

            <div className="pw-card p-5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Monthly Quota
              </p>
              <p className="mt-2 text-2xl font-bold text-navy">
                {quota.used_count} / {quota.quota_limit}
              </p>
              <div className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100">
                <div
                  className={`h-full rounded-full transition-all ${
                    pct >= 100 ? "bg-[#943A33]" : pct >= 80 ? "bg-sand-deep" : "bg-[#3F6248]"
                  }`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>

            <div className="pw-card p-5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Remaining Quota
              </p>
              <p className="mt-2 text-2xl font-bold text-navy">{quota.remaining}</p>
              <p className="mt-1 text-xs text-slate-500">Leads left this period</p>
            </div>

            <div className="pw-card p-5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Total Leads Received
              </p>
              <p className="mt-2 text-2xl font-bold text-navy">{data?.total_leads_received ?? 0}</p>
              <p className="mt-1 text-xs text-slate-500">All-time leads</p>
            </div>
          </div>

          <div className="pw-card p-5">
            <h2 className="text-xs font-bold uppercase tracking-wide text-slate-500">
              Assigned Services
            </h2>
            <div className="mt-3 flex flex-wrap gap-2">
              {data?.services?.map((s: any) => (
                <span
                  key={s.id}
                  className="inline-flex items-center gap-2 rounded-lg border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-navy"
                >
                  {s.name}
                  <StatusBadge status={s.is_mandatory ? "mandatory" : "optional"} />
                </span>
              ))}
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-3">
            <div className="pw-card overflow-hidden lg:col-span-2">
              <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
                <h2 className="text-sm font-bold text-navy">Recent Assigned Leads</h2>
                <Link href="/provider/leads" className="text-xs font-semibold text-taupe hover:underline">
                  View all
                </Link>
              </div>
              {data?.recent_leads?.length > 0 ? (
                <div className="divide-y divide-slate-100">
                  {data.recent_leads.map((lead: any) => (
                    <div key={lead.assignment_id} className="px-6 py-4 hover:bg-slate-50/70">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-semibold text-slate-600">
                            {lead.reference_code}
                          </span>
                          <StatusBadge status={lead.assignment_role} />
                        </div>
                        <span className="text-xs text-slate-400">
                          {formatDateTime(lead.assigned_at)}
                        </span>
                      </div>
                      <p className="mt-1.5 text-sm font-bold text-navy">
                        {lead.customer_name} · <span className="font-medium text-slate-600">{lead.city}</span>
                      </p>
                      <p className="mt-0.5 text-xs font-medium text-taupe">{lead.service_name}</p>
                      <p className="mt-1 line-clamp-2 text-xs text-slate-600">{lead.description}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="px-6 py-12 text-center text-sm text-slate-500">
                  No leads assigned yet. New customer enquiries will appear here automatically.
                </div>
              )}
            </div>

            <div className="pw-card overflow-hidden">
              <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
                <h2 className="text-sm font-bold text-navy">Recent Alerts</h2>
                <Link href="/provider/notifications" className="text-xs font-semibold text-taupe hover:underline">
                  All
                </Link>
              </div>
              {data?.recent_notifications?.length > 0 ? (
                <div className="divide-y divide-slate-100">
                  {data.recent_notifications.map((n: any) => (
                    <div key={n.id} className="px-5 py-3.5">
                      <p className="text-xs font-bold text-navy">{n.title}</p>
                      <p className="mt-0.5 line-clamp-2 text-xs text-slate-600">{n.message}</p>
                      <p className="mt-1 text-[11px] text-slate-400">{formatDateTime(n.created_at)}</p>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="px-5 py-10 text-center text-xs text-slate-500">
                  No notifications yet.
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </PortalShell>
  );
}
