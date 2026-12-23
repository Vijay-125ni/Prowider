"use client";

import React, { useCallback, useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useRealtime } from "@/lib/realtime-context";
import { formatDateTime } from "@/lib/types";

export default function AdminNotificationsPage() {
  const { lastEvent } = useRealtime();
  const [data, setData] = useState<any>({ notifications: [], logs: [], summary: {} });
  const [statusFilter, setStatusFilter] = useState("all");
  const [retrying, setRetrying] = useState(false);
  const [feedback, setFeedback] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await apiFetch(`/api/admin/notifications?status=${statusFilter}&page_size=40`);
      setData(res);
    } catch {
      // ignore
    }
  }, [statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  useEffect(() => {
    if (lastEvent?.type === "notification_created" || lastEvent?.type === "notification_updated") {
      load();
    }
  }, [lastEvent, load]);

  const retryAll = async () => {
    setRetrying(true);
    setFeedback("");
    try {
      const res = await apiFetch<{ attempted: number; delivered: number; failed: number }>(
        "/api/admin/notifications/retry-failed",
        { method: "POST" }
      );
      setFeedback(`Retried ${res.attempted}: ${res.delivered} delivered, ${res.failed} failed.`);
      await load();
    } catch (e: any) {
      setFeedback(e.message || "Retry failed.");
    } finally {
      setRetrying(false);
    }
  };

  const retryOne = async (id: string) => {
    await apiFetch(`/api/admin/notifications/${id}/retry`, { method: "POST" });
    await load();
  };

  const s = data.summary || {};

  return (
    <PortalShell
      allowedRole="admin"
      pageTitle="Notification Operations"
    >
      <div className="space-y-6">
        <div className="grid gap-4 sm:grid-cols-4">
          {[
            { label: "Total", value: s.total ?? 0 },
            { label: "Delivered", value: s.delivered ?? 0 },
            { label: "Failed", value: s.failed ?? 0 },
            { label: "Pending", value: s.pending ?? 0 },
          ].map((c) => (
            <div key={c.label} className="pw-card p-5">
              <p className="text-xs font-semibold uppercase text-slate-500">{c.label}</p>
              <p className="mt-1 text-2xl font-bold text-navy">{c.value}</p>
            </div>
          ))}
        </div>

        <div className="pw-card flex flex-wrap items-center justify-between gap-3 p-4">
          <select className="pw-input w-48" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="all">All delivery states</option>
            <option value="delivered">Delivered</option>
            <option value="failed">Failed</option>
            <option value="pending">Pending</option>
          </select>
          <button type="button" onClick={retryAll} disabled={retrying} className="pw-btn-primary">
            {retrying ? "Retrying..." : "Retry All Failed Notifications"}
          </button>
        </div>

        {feedback && (
          <div className="rounded-lg border border-sand bg-sand-soft px-4 py-2.5 text-sm font-medium text-charcoal">
            {feedback}
          </div>
        )}

        <div className="pw-card overflow-hidden">
          <div className="border-b border-slate-100 px-6 py-4">
            <h2 className="text-sm font-bold text-navy">Notification Records</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Recipient</th>
                  <th className="px-4 py-3">Title & Message</th>
                  <th className="px-4 py-3">Delivery</th>
                  <th className="px-4 py-3">Retries</th>
                  <th className="px-4 py-3">Time</th>
                  <th className="px-4 py-3">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {(data.notifications || []).map((n: any) => (
                  <tr key={n.id} className="align-top">
                    <td className="px-4 py-3">
                      <p className="font-semibold text-navy">{n.recipient_name || "User"}</p>
                      <p className="text-slate-500">{n.recipient_email} ({n.recipient_role})</p>
                    </td>
                    <td className="max-w-md px-4 py-3">
                      <p className="font-bold text-navy">{n.title}</p>
                      <p className="text-slate-600">{n.message}</p>
                      {n.last_error && <p className="mt-1 text-[#8F2D27]">{n.last_error}</p>}
                    </td>
                    <td className="px-4 py-3"><StatusBadge status={n.delivery_status} /></td>
                    <td className="px-4 py-3 font-semibold text-navy">{n.retry_count}</td>
                    <td className="whitespace-nowrap px-4 py-3 text-slate-500">{formatDateTime(n.created_at)}</td>
                    <td className="px-4 py-3">
                      {n.delivery_status !== "delivered" && (
                        <button type="button" onClick={() => retryOne(n.id)} className="pw-btn-secondary px-2 py-1 text-xs">
                          Retry
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </PortalShell>
  );
}
