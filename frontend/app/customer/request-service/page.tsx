"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { ServiceItem } from "@/lib/types";

export default function RequestServicePage() {
  const { user } = useAuth();
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [form, setForm] = useState({
    customer_name: "",
    mobile_number: "",
    city: "",
    service_id: "",
    description: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<any>(null);

  useEffect(() => {
    if (user) {
      setForm((prev) => ({
        ...prev,
        customer_name: prev.customer_name || user.full_name || "",
        mobile_number: prev.mobile_number || user.phone_number || "",
      }));
    }
  }, [user]);

  useEffect(() => {
    apiFetch<{ services: ServiceItem[] }>("/api/public/services", { skipAuthRefresh: true })
      .then((res) => {
        const list = res.services || [];
        setServices(list);
        if (list.length > 0) {
          setForm((prev) => ({ ...prev, service_id: prev.service_id || list[0].id }));
        }
      })
      .catch(() => setServices([]));
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setResult(null);
    if (!form.service_id) {
      setError("Please select a service type.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiFetch("/api/enquiries", {
        method: "POST",
        body: JSON.stringify(form),
      });
      setResult(res);
      setForm((prev) => ({ ...prev, description: "" }));
    } catch (err: any) {
      setError(err.message || "Failed to submit enquiry.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <PortalShell
      allowedRole="customer"
      pageTitle="Request a Service"
      
    >
      <div className="mx-auto max-w-2xl space-y-6">
        {result && (
          <div className="pw-card border-[#CBD8C6] bg-[#EEF2EC]/80 p-6">
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-bold text-charcoal">
                  Enquiry Submitted ({result.enquiry?.reference_code})
                </h3>
                <StatusBadge status={result.enquiry?.allocation_status || "pending"} />
              </div>
              <p className="text-sm text-[#2F5238]">{result.message}</p>
              {result.enquiry?.assigned_providers?.length > 0 && (
                <div className="mt-3 rounded-lg border border-[#CBD8C6] bg-white p-3.5">
                  <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                    Assigned Providers ({result.enquiry.assigned_providers.length})
                  </p>
                  <ul className="mt-2 space-y-1.5 text-sm">
                    {result.enquiry.assigned_providers.map((p: any, idx: number) => (
                      <li key={idx} className="flex items-center justify-between text-navy">
                        <span className="font-semibold">{p.business_name}</span>
                        <span className="text-xs text-slate-500">{p.city}</span>
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <div className="pt-2">
                <Link href="/customer/enquiries" className="text-sm font-semibold text-taupe hover:underline">
                  View all my enquiries
                </Link>
              </div>
            </div>
          </div>
        )}

        <div className="pw-card p-6 sm:p-8">
          <h2 className="text-xl font-bold text-navy">Service Request Form</h2>
          <p className="mt-1 text-sm text-slate-500">
            The same phone number cannot send the same service request twice. You can request a different service anytime.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && (
              <div className="rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] px-3.5 py-3 text-sm text-[#8F2D27]">
                {error}
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="pw-label">Customer Name</label>
                <input
                  className="pw-input"
                  placeholder="Enter your full name"
                  value={form.customer_name}
                  onChange={(e) => setForm({ ...form, customer_name: e.target.value })}
                  required
                />
              </div>
              <div>
                <label className="pw-label">Mobile Number</label>
                <input
                  type="tel"
                  className="pw-input"
                  placeholder="9876543210"
                  value={form.mobile_number}
                  onChange={(e) => setForm({ ...form, mobile_number: e.target.value })}
                  required
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="pw-label">City</label>
                <input
                  className="pw-input"
                  placeholder="Bengaluru"
                  value={form.city}
                  onChange={(e) => setForm({ ...form, city: e.target.value })}
                  required
                />
              </div>
              <div>
                <label className="pw-label">Service Type</label>
                <select
                  className="pw-input"
                  value={form.service_id}
                  onChange={(e) => setForm({ ...form, service_id: e.target.value })}
                  required
                >
                  <option value="">Select a service...</option>
                  {services.map((svc) => (
                    <option key={svc.id} value={svc.id}>
                      {svc.name}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div>
              <label className="pw-label">What do you need help with?</label>
              <textarea
                className="pw-input min-h-[120px]"
                placeholder="Write a short note about the work, timing, and details..."
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                minLength={5}
                required
              />
            </div>

            <button type="submit" disabled={submitting} className="pw-btn-accent w-full py-3">
              {submitting ? "Submitting..." : "Submit Service Request"}
            </button>
          </form>
        </div>
      </div>
    </PortalShell>
  );
}
