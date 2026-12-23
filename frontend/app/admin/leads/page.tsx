"use client";

import React, { useCallback, useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useRealtime } from "@/lib/realtime-context";
import { formatDateTime, type ServiceItem } from "@/lib/types";

export default function AdminLeadsPage() {
  const { lastEvent } = useRealtime();
  const [leads, setLeads] = useState<any[]>([]);
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [statusFilter, setStatusFilter] = useState("all");
  const [serviceId, setServiceId] = useState("all");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [retrying, setRetrying] = useState(false);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    apiFetch<{ services: ServiceItem[] }>("/api/admin/services")
      .then((res) => setServices(res.services || []))
      .catch(() => setServices([]));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({ status: statusFilter, service_id: serviceId });
      if (search.trim()) qs.set("search", search.trim());
      const res = await apiFetch<{ leads: any[] }>(`/api/admin/leads?${qs.toString()}`);
      setLeads(res.leads || []);
    } catch {
      setLeads([]);
    } finally {
      setLoading(false);
    }
  }, [statusFilter, serviceId, search]);

  useEffect(() => {
    const t = setTimeout(load, 200);
    return () => clearTimeout(t);
  }, [load]);

  useEffect(() => {
    if (lastEvent && ["lead_assigned", "lead_allocation_pending"].includes(lastEvent.type)) {
      load();
    }
  }, [lastEvent, load]);

  const handleRetryPending = async () => {
    setRetrying(true);
    setMsg("");
    try {
      const res = await apiFetch<{ attempted: number; allocated: number; still_pending: number }>(
        "/api/admin/leads/retry-pending",
        { method: "POST" }
      );
      setMsg(`Retry complete: ${res.allocated} allocated, ${res.still_pending} still pending (of ${res.attempted}).`);
      await load();
    } catch (e: any) {
      setMsg(e.message || "Retry failed.");
    } finally {
      setRetrying(false);
    }
  };

  return (
    <PortalShell
      allowedRole="admin"
      pageTitle="All Enquiries & Lead Assignments"
    >
      <div className="space-y-4">
        <div className="pw-card flex flex-col gap-3 p-4 lg:flex-row lg:items-center">
          <input
            className="pw-input flex-1"
            placeholder="Search reference, customer, mobile, city..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select className="pw-input lg:w-44" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="all">All statuses</option>
            <option value="allocated">Allocated</option>
            <option value="pending">Pending</option>
            <option value="failed">Failed</option>
          </select>
          <select className="pw-input lg:w-60" value={serviceId} onChange={(e) => setServiceId(e.target.value)}>
            <option value="all">All services</option>
            {services.map((s) => (
              <option key={s.id} value={s.id}>{s.name}</option>
            ))}
          </select>
          <button type="button" onClick={handleRetryPending} disabled={retrying} className="pw-btn-primary shrink-0">
            {retrying ? "Retrying..." : "Retry Pending"}
          </button>
        </div>

        {msg && (
          <div className="rounded-lg border border-sand bg-sand-soft px-4 py-2.5 text-sm font-medium text-charcoal">
            {msg}
          </div>
        )}

        <div className="pw-card overflow-hidden">
          {loading ? (
            <div className="p-8 text-sm text-slate-500">Loading enquiries...</div>
          ) : leads.length === 0 ? (
            <div className="p-12 text-center text-sm text-slate-500">No enquiries match the selected filters.</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3">Reference</th>
                    <th className="px-5 py-3">Customer</th>
                    <th className="px-5 py-3">Service</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Assigned Providers / Reason</th>
                    <th className="px-5 py-3">Created</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {leads.map((l) => (
                    <tr key={l.id} className="align-top hover:bg-slate-50/70">
                      <td className="px-5 py-3.5 font-mono text-xs font-semibold text-navy">{l.reference_code}</td>
                      <td className="px-5 py-3.5">
                        <p className="font-semibold text-navy">{l.customer_name}</p>
                        <p className="text-xs text-slate-500">{l.mobile_number} · {l.city}</p>
                      </td>
                      <td className="px-5 py-3.5 text-xs font-medium text-taupe">{l.service_name}</td>
                      <td className="px-5 py-3.5"><StatusBadge status={l.allocation_status} /></td>
                      <td className="px-5 py-3.5">
                        {l.assignments?.length > 0 ? (
                          <div className="flex flex-wrap gap-1.5">
                            {l.assignments.map((a: any) => (
                              <span
                                key={a.id}
                                className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                                  a.assignment_role === "mandatory"
                                    ? "border-sand-deep/60 bg-sand-soft text-charcoal"
                                    : "border-slate-300 bg-slate-100 text-taupe"
                                }`}
                                title={a.business_name}
                              >
                                {a.provider_code} ({a.assignment_role === "mandatory" ? "M" : "O"})
                              </span>
                            ))}
                          </div>
                        ) : (
                          <p className="text-xs text-[#6B5427]">{l.allocation_reason || "Pending allocation"}</p>
                        )}
                      </td>
                      <td className="whitespace-nowrap px-5 py-3.5 text-xs text-slate-500">{formatDateTime(l.created_at)}</td>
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
