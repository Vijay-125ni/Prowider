"use client";

import React, { useCallback, useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import { useRealtime } from "@/lib/realtime-context";
import { formatCurrency, formatDateTime } from "@/lib/types";

export default function ProviderSubscriptionPage() {
  const { lastEvent } = useRealtime();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [creating, setCreating] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");

  const load = useCallback(async () => {
    try {
      const res = await apiFetch("/api/providers/me/subscription");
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
    if (lastEvent?.type === "subscription_activated" || lastEvent?.type === "quota_updated") {
      load();
    }
  }, [lastEvent, load]);

  const handleSubscribe = async () => {
    setCreating(true);
    setMsg("");
    setErr("");
    try {
      const res = await apiFetch<{ message: string; payment: any }>("/api/subscribe", {
        method: "POST",
        body: JSON.stringify({ plan_name: "Standard Monthly (10 Leads)" }),
      });
      setMsg(
        `Created pending payment ${res.payment?.payment_ref}. Your plan turns active after the payment is confirmed.`
      );
      await load();
    } catch (e: any) {
      setErr(e.message || "Could not create payment.");
    } finally {
      setCreating(false);
    }
  };

  const currentSub = data?.current_subscription;

  return (
    <PortalShell
      allowedRole="provider"
      pageTitle="Subscription & Billing"
      pageSubtitle="Monthly lead plans and payment history."
    >
      <div className="space-y-6">
        <div className="grid gap-6 lg:grid-cols-3">
          <div className="pw-card p-6 lg:col-span-2">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Current Period ({data?.current_period_key || "—"})
                </p>
                <h2 className="mt-1 text-xl font-bold text-navy">
                  {currentSub?.plan_name || "Standard Monthly (10 Leads)"}
                </h2>
              </div>
              <StatusBadge status={currentSub?.status || "none"} />
            </div>

            <div className="mt-6 grid gap-4 sm:grid-cols-3">
              <div className="rounded-lg bg-slate-50 p-3.5">
                <p className="text-xs text-slate-500">Monthly Price</p>
                <p className="mt-1 text-lg font-bold text-navy">
                  {formatCurrency(currentSub?.amount || 2999, currentSub?.currency || "INR")}
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3.5">
                <p className="text-xs text-slate-500">Lead Quota</p>
                <p className="mt-1 text-lg font-bold text-navy">
                  {currentSub?.quota_limit || 10} leads
                </p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3.5">
                <p className="text-xs text-slate-500">Quota Reset Applied</p>
                <p className="mt-1 text-lg font-bold text-navy">
                  {currentSub?.quota_reset_applied ? "Yes (1x)" : "Pending"}
                </p>
              </div>
            </div>

            {msg && (
              <div className="mt-4 rounded-lg border border-[#CBD8C6] bg-[#EEF2EC] p-3 text-xs text-[#2F5238]">
                {msg}
              </div>
            )}
            {err && (
              <div className="mt-4 rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] p-3 text-xs text-[#8F2D27]">
                {err}
              </div>
            )}

            <div className="mt-6">
              <button
                type="button"
                disabled={creating}
                onClick={handleSubscribe}
                className="pw-btn-primary"
              >
                {creating ? "Creating..." : "Create Pending Subscription Payment"}
              </button>
            </div>
          </div>

          <div className="pw-card flex flex-col justify-between bg-navy p-6 text-white">
            <div>
              <h3 className="text-base font-bold">Verified Payment Activation</h3>
              <p className="mt-2 text-xs leading-relaxed text-slate-300">
                Your plan only turns active after the server confirms your payment
                webhook signature. Each billing period resets your monthly quota once.
              </p>
            </div>
            <p className="mt-4 text-[11px] text-slate-400">
              Admins can simulate payments in Admin → Test Tools.
            </p>
          </div>
        </div>

        <div className="pw-card overflow-hidden">
          <div className="border-b border-slate-100 px-6 py-4">
            <h3 className="text-sm font-bold text-navy">Payment History</h3>
          </div>
          {loading ? (
            <div className="p-6 text-sm text-slate-500">Loading payment records...</div>
          ) : !data?.payments?.length ? (
            <div className="p-10 text-center text-sm text-slate-500">
              No payment records yet.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-6 py-3">Payment Ref</th>
                    <th className="px-6 py-3">Period</th>
                    <th className="px-6 py-3">Amount</th>
                    <th className="px-6 py-3">Quota</th>
                    <th className="px-6 py-3">Status</th>
                    <th className="px-6 py-3">Date</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.payments.map((p: any) => (
                    <tr key={p.id}>
                      <td className="px-6 py-3.5 font-mono text-xs font-semibold text-navy">
                        {p.payment_ref}
                      </td>
                      <td className="px-6 py-3.5 text-slate-600">{p.period_key}</td>
                      <td className="px-6 py-3.5 font-semibold text-navy">
                        {formatCurrency(p.amount, p.currency)}
                      </td>
                      <td className="px-6 py-3.5 text-slate-600">{p.quota_granted} leads</td>
                      <td className="px-6 py-3.5">
                        <StatusBadge status={p.status} />
                      </td>
                      <td className="px-6 py-3.5 text-xs text-slate-500">
                        {formatDateTime(p.created_at)}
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
