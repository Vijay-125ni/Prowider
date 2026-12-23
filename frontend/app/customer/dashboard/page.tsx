"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useRealtime } from "@/lib/realtime-context";
import { formatDateTime } from "@/lib/types";

export default function CustomerDashboardPage() {
  const { user } = useAuth();
  const { lastEvent, unreadCount } = useRealtime();
  const [enquiries, setEnquiries] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ enquiries: any[] }>("/api/enquiries/my?page=1&page_size=20");
      setEnquiries(res.enquiries || []);
    } catch {
      setEnquiries([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (lastEvent && ["lead_assigned", "notification_created"].includes(lastEvent.type)) {
      load();
    }
  }, [lastEvent, load]);

  const allocated = enquiries.filter((e) => e.allocation_status === "allocated").length;
  const pending = enquiries.filter((e) => e.allocation_status !== "allocated").length;

  return (
    <PortalShell
      allowedRole="customer"
      pageTitle={`Welcome back, ${user?.full_name?.split(" ")[0] || "Customer"}`}
    >
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: "Total Enquiries", value: enquiries.length },
            { label: "Matched & Assigned", value: allocated },
            { label: "Waiting", value: pending },
            { label: "Unread Updates", value: unreadCount },
          ].map((stat) => (
            <div key={stat.label} className="pw-card p-5">
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {stat.label}
              </p>
              <p className="mt-2 text-2xl font-bold text-navy">{loading ? "—" : stat.value}</p>
            </div>
          ))}
        </div>

        <div className="pw-card flex flex-col justify-between gap-4 bg-navy p-6 text-white sm:flex-row sm:items-center">
          <div>
            <h2 className="text-lg font-bold">Need a trusted service provider?</h2>
            <p className="mt-1 text-sm text-slate-300">
              Send one request and we match it with available providers for you.
            </p>
          </div>
          <Link href="/customer/request-service" className="pw-btn-accent shrink-0">
            Request a Service
          </Link>
        </div>

        <div className="pw-card overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
            <h2 className="text-sm font-bold text-navy">Recent Service Enquiries</h2>
            <Link href="/customer/enquiries" className="text-xs font-semibold text-taupe hover:underline">
              View all
            </Link>
          </div>
          {loading ? (
            <div className="space-y-3 p-6">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-12 animate-pulse rounded-lg bg-slate-100" />
              ))}
            </div>
          ) : enquiries.length === 0 ? (
            <div className="px-6 py-12 text-center">
              <p className="text-sm font-semibold text-navy">No enquiries yet</p>
              <p className="mt-1 text-xs text-slate-500">
                Send your first request to get connected with verified providers.
              </p>
              <Link href="/customer/request-service" className="pw-btn-primary mt-4">
                Request Service
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-6 py-3">Reference</th>
                    <th className="px-6 py-3">Service</th>
                    <th className="px-6 py-3">City</th>
                    <th className="px-6 py-3">Status</th>
                    <th className="px-6 py-3">Matched Providers</th>
                    <th className="px-6 py-3">Submitted</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {enquiries.slice(0, 6).map((e) => (
                    <tr key={e.id} className="hover:bg-slate-50/70">
                      <td className="px-6 py-3.5 font-mono text-xs font-semibold text-navy">
                        {e.reference_code}
                      </td>
                      <td className="px-6 py-3.5 font-medium text-navy">{e.service_name}</td>
                      <td className="px-6 py-3.5 text-slate-600">{e.city}</td>
                      <td className="px-6 py-3.5">
                        <StatusBadge status={e.allocation_status} />
                      </td>
                      <td className="px-6 py-3.5 text-xs text-slate-600">
                        {e.assigned_providers?.length > 0
                          ? `${e.assigned_providers.length} providers assigned`
                          : e.allocation_reason || "Waiting"}
                      </td>
                      <td className="px-6 py-3.5 text-xs text-slate-500">
                        {formatDateTime(e.created_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </PortalShell>
  );
}
