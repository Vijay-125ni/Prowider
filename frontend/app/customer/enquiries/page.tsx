"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useRealtime } from "@/lib/realtime-context";
import { formatDateTime } from "@/lib/types";

export default function CustomerEnquiriesPage() {
  const { lastEvent } = useRealtime();
  const [enquiries, setEnquiries] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    try {
      const res = await apiFetch<{ enquiries: any[] }>("/api/enquiries/my?page=1&page_size=50");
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
    if (lastEvent && ["lead_assigned", "lead_allocation_pending"].includes(lastEvent.type)) {
      load();
    }
  }, [lastEvent, load]);

  return (
    <PortalShell
      allowedRole="customer"
      pageTitle="My Enquiries"
      
    >
      <div className="space-y-4">
        <div className="flex justify-end">
          <Link href="/customer/request-service" className="pw-btn-accent">
            New Service Request
          </Link>
        </div>

        <div className="space-y-4">
          {loading ? (
            <div className="space-y-3">
              {[1, 2, 3].map((i) => (
                <div key={i} className="pw-card h-28 animate-pulse bg-slate-100" />
              ))}
            </div>
          ) : enquiries.length === 0 ? (
            <div className="pw-card p-12 text-center">
              <p className="text-sm font-semibold text-navy">No enquiries submitted yet.</p>
              <Link href="/customer/request-service" className="pw-btn-primary mt-4">
                Submit Your First Request
              </Link>
            </div>
          ) : (
            enquiries.map((e) => (
              <div key={e.id} className="pw-card p-6">
                <div className="flex flex-col justify-between gap-3 border-b border-slate-100 pb-4 sm:flex-row sm:items-start">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-bold text-slate-700">
                        {e.reference_code}
                      </span>
                      <StatusBadge status={e.allocation_status} />
                    </div>
                    <h3 className="mt-2 text-base font-bold text-navy">{e.service_name}</h3>
                    <p className="mt-1 text-sm text-slate-600">{e.description}</p>
                  </div>
                  <div className="text-left text-xs text-slate-500 sm:text-right">
                    <p className="font-semibold text-navy">{e.city}</p>
                    <p>{e.mobile_number}</p>
                    <p className="mt-1">{formatDateTime(e.created_at)}</p>
                  </div>
                </div>
                <div className="mt-4">
                  {e.assigned_providers?.length > 0 ? (
                    <div>
                      <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                        Matched Service Providers ({e.assigned_providers.length})
                      </p>
                      <div className="mt-2 grid gap-2 sm:grid-cols-3">
                        {e.assigned_providers.map((p: any, idx: number) => (
                          <div key={idx} className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs">
                            <p className="font-semibold text-navy">{p.business_name}</p>
                            <p className="text-slate-500">{p.city}</p>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <p className="text-xs text-[#6B5427]">
                      Status note: {e.allocation_reason || "Waiting for provider assignment."}
                    </p>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
    </PortalShell>
  );
}
