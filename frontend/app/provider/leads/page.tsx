"use client";

import React, { useCallback, useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useRealtime } from "@/lib/realtime-context";
import { formatDateTime, type ServiceItem } from "@/lib/types";

export default function ProviderLeadsPage() {
  const { lastEvent } = useRealtime();
  const [leads, setLeads] = useState<any[]>([]);
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [search, setSearch] = useState("");
  const [serviceId, setServiceId] = useState("");
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const pageSize = 10;

  useEffect(() => {
    apiFetch<{ services: ServiceItem[] }>("/api/public/services", { skipAuthRefresh: true })
      .then((res) => setServices(res.services || []))
      .catch(() => setServices([]));
  }, []);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (search.trim()) qs.set("search", search.trim());
      if (serviceId) qs.set("service_id", serviceId);
      const res = await apiFetch<{ leads: any[]; pagination: { total: number } }>(
        `/api/providers/me/leads?${qs.toString()}`
      );
      setLeads(res.leads || []);
      setTotal(res.pagination?.total || 0);
    } catch {
      setLeads([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [page, search, serviceId]);

  useEffect(() => {
    const t = setTimeout(() => {
      load();
    }, 200);
    return () => clearTimeout(t);
  }, [load]);

  useEffect(() => {
    if (lastEvent?.type === "lead_assigned") {
      load();
    }
  }, [lastEvent, load]);

  const totalPages = Math.max(1, Math.ceil(total / pageSize));

  return (
    <PortalShell
      allowedRole="provider"
      pageTitle="My Leads"
      pageSubtitle="Customer enquiries assigned only to your business."
    >
      <div className="space-y-4">
        <div className="pw-card flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
          <input
            className="pw-input flex-1"
            placeholder="Search customer, phone, city, reference..."
            value={search}
            onChange={(e) => {
              setPage(1);
              setSearch(e.target.value);
            }}
          />
          <select
            className="pw-input sm:w-64"
            value={serviceId}
            onChange={(e) => {
              setPage(1);
              setServiceId(e.target.value);
            }}
          >
            <option value="">All services</option>
            {services.map((s) => (
              <option key={s.id} value={s.id}>
                {s.name}
              </option>
            ))}
          </select>
        </div>

        <div className="pw-card overflow-hidden">
          {loading ? (
            <div className="space-y-3 p-6">
              {[1, 2, 3, 4].map((i) => (
                <div key={i} className="h-14 animate-pulse rounded-lg bg-slate-100" />
              ))}
            </div>
          ) : leads.length === 0 ? (
            <div className="px-6 py-16 text-center">
              <p className="text-sm font-semibold text-navy">No matching leads found</p>
              <p className="mt-1 text-xs text-slate-500">
                Try changing your search filter or wait for new customer enquiries.
              </p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3">Reference</th>
                    <th className="px-5 py-3">Customer</th>
                    <th className="px-5 py-3">City</th>
                    <th className="px-5 py-3">Service</th>
                    <th className="px-5 py-3">Details</th>
                    <th className="px-5 py-3">Type</th>
                    <th className="px-5 py-3">Assigned</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {leads.map((l) => (
                    <tr key={l.assignment_id} className="align-top hover:bg-slate-50/70">
                      <td className="px-5 py-3.5 font-mono text-xs font-semibold text-navy">
                        {l.reference_code}
                      </td>
                      <td className="px-5 py-3.5">
                        <p className="font-semibold text-navy">{l.customer_name}</p>
                        <p className="mt-0.5 text-xs text-slate-500">{l.mobile_number}</p>
                      </td>
                      <td className="px-5 py-3.5 text-slate-600">{l.city}</td>
                      <td className="px-5 py-3.5 text-xs font-medium text-taupe">
                        {l.service_name}
                      </td>
                      <td className="max-w-xs px-5 py-3.5 text-xs text-slate-600">
                        {l.description}
                      </td>
                      <td className="px-5 py-3.5">
                        <StatusBadge status={l.assignment_role} />
                      </td>
                      <td className="px-5 py-3.5 whitespace-nowrap text-xs text-slate-500">
                        {formatDateTime(l.assigned_at)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {total > pageSize && (
            <div className="flex items-center justify-between border-t border-slate-100 px-5 py-3 text-xs text-slate-600">
              <span>
                Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, total)} of {total}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="pw-btn-secondary px-2.5 py-1.5 text-xs"
                >
                  Prev
                </button>
                <span className="font-semibold">
                  {page} / {totalPages}
                </span>
                <button
                  type="button"
                  disabled={page >= totalPages}
                  onClick={() => setPage((p) => p + 1)}
                  className="pw-btn-secondary px-2.5 py-1.5 text-xs"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </PortalShell>
  );
}
