"use client";

import React, { useCallback, useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import type { ServiceItem } from "@/lib/types";

export default function AdminTestToolsPage() {
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [state, setState] = useState<any>(null);
  const [selectedServiceId, setSelectedServiceId] = useState("");
  const [selectedProviderId, setSelectedProviderId] = useState("");

  // Custom enquiry test controls
  const [customCount, setCustomCount] = useState(5);
  const [customCity, setCustomCity] = useState("Bengaluru");
  const [customPrefix, setCustomPrefix] = useState("Custom Test");
  const [customMobile, setCustomMobile] = useState("");
  const [includeDuplicates, setIncludeDuplicates] = useState(false);

  const [running, setRunning] = useState<string | null>(null);
  const [suiteResult, setSuiteResult] = useState<any>(null);
  const [loadResult, setLoadResult] = useState<any>(null);
  const [webhookResult, setWebhookResult] = useState<any>(null);
  const [actionMsg, setActionMsg] = useState("");

  const loadState = useCallback(async () => {
    try {
      const [svcRes, stRes] = await Promise.all([
        apiFetch<{ services: ServiceItem[] }>("/api/admin/services"),
        apiFetch("/api/admin/test/state"),
      ]);
      const svcs = svcRes.services || [];
      setServices(svcs);
      setState(stRes);
      if (!selectedServiceId && svcs.length > 0) setSelectedServiceId(svcs[0].id);
      if (!selectedProviderId && stRes?.provider_quotas?.length > 0) {
        setSelectedProviderId(stRes.provider_quotas[0].id);
      }
    } catch {
      // ignore
    }
  }, [selectedServiceId, selectedProviderId]);

  useEffect(() => {
    loadState();
  }, [loadState]);

  const runSuite = async () => {
    setRunning("suite");
    setActionMsg("");
    try {
      const res = await apiFetch("/api/admin/test/run-suite", { method: "POST" });
      setSuiteResult(res);
    } catch (e: any) {
      setActionMsg(e.message || "Diagnostics failed.");
    } finally {
      setRunning(null);
    }
  };

  const runEnquiryTest = async (count: number) => {
    if (!selectedServiceId) {
      setActionMsg("Create at least one service in Admin -> Services first.");
      return;
    }
    setRunning(`enq-${count}`);
    setActionMsg("");
    setLoadResult(null);
    try {
      const res = await apiFetch("/api/admin/test/generate-enquiries", {
        method: "POST",
        body: JSON.stringify({
          service_id: selectedServiceId,
          count,
          city: customCity.trim() || "Bengaluru",
          prefix: customPrefix.trim() || "Custom Test",
          custom_mobile: customMobile.trim() || undefined,
          include_duplicates: includeDuplicates,
        }),
      });
      setLoadResult(res);
      await loadState();
    } catch (e: any) {
      setActionMsg(e.message || "Custom enquiry test failed.");
    } finally {
      setRunning(null);
    }
  };

  const runWebhook = async (action: "success" | "failed" | "duplicate_last" | "invalid_signature") => {
    setRunning(`wh-${action}`);
    setWebhookResult(null);
    setActionMsg("");
    try {
      const res = await apiFetch("/api/admin/test/simulate-webhook", {
        method: "POST",
        body: JSON.stringify({
          provider_id: selectedProviderId || undefined,
          action,
        }),
      });
      setWebhookResult(res);
      await loadState();
    } catch (e: any) {
      setActionMsg(e.message || "Webhook test failed.");
    } finally {
      setRunning(null);
    }
  };

  const retryAllocations = async () => {
    setRunning("retry-alloc");
    try {
      const res = await apiFetch<{ attempted: number; allocated: number; still_pending: number }>(
        "/api/admin/test/retry-allocations",
        { method: "POST" }
      );
      setActionMsg(`Allocation retry: ${res.allocated} allocated, ${res.still_pending} still pending (of ${res.attempted}).`);
      await loadState();
    } catch (e: any) {
      setActionMsg(e.message || "Failed.");
    } finally {
      setRunning(null);
    }
  };

  const retryNotifications = async () => {
    setRunning("retry-notif");
    try {
      const res = await apiFetch<{ attempted: number; delivered: number; failed: number }>(
        "/api/admin/test/retry-notifications",
        { method: "POST" }
      );
      setActionMsg(`Notification retry: ${res.delivered} delivered, ${res.failed} failed (of ${res.attempted}).`);
      await loadState();
    } catch (e: any) {
      setActionMsg(e.message || "Failed.");
    } finally {
      setRunning(null);
    }
  };

  const toggleNotifFailureSim = async () => {
    const nextVal = !state?.simulate_notification_failure;
    await apiFetch("/api/admin/settings", {
      method: "PATCH",
      body: JSON.stringify({ simulate_notification_failure: nextVal }),
    });
    setActionMsg(`Simulated notification failure ${nextVal ? "ENABLED" : "DISABLED"}.`);
    await loadState();
  };

  const distEntries = Object.entries((loadResult?.provider_distribution || {}) as Record<string, number>).sort();
  const maxDist = distEntries.reduce((acc, [, v]) => Math.max(acc, v), 1);

  return (
    <PortalShell
      allowedRole="admin"
      pageTitle="Custom Tests & Diagnostics"
      pageSubtitle="Run live checks across the application, custom enquiry batches, duplicate guards, quotas, and payment webhooks."
    >
      <div className="space-y-6">
        {actionMsg && (
          <div className="rounded-lg border border-sand bg-sand-soft px-4 py-3 text-sm font-medium text-charcoal">
            {actionMsg}
          </div>
        )}

        {/* Application Health & Feature Test Suite */}
        <div className="pw-card p-6">
          <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
            <div>
              <h2 className="text-base font-bold text-navy">Application Health & Feature Checks</h2>
              <p className="mt-0.5 text-xs text-slate-500">
                Verify database transactions, unique indexes, active services, provider quotas, HMAC security, and queues.
              </p>
            </div>
            <button
              type="button"
              disabled={!!running}
              onClick={runSuite}
              className="pw-btn-primary shrink-0"
            >
              {running === "suite" ? "Running Checks..." : "Run Application Checks"}
            </button>
          </div>

          {suiteResult && (
            <div className="mt-5 space-y-3">
              <div className="flex items-center gap-3 text-xs font-semibold">
                <span className="rounded-full bg-[#EEF2EC] px-3 py-1 text-[#2F5238]">
                  {suiteResult.passed} / {suiteResult.total} Passed
                </span>
                {suiteResult.failed > 0 && (
                  <span className="rounded-full bg-[#F8ECEB] px-3 py-1 text-[#8F2D27]">
                    {suiteResult.failed} Attention Needed
                  </span>
                )}
              </div>
              <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                {suiteResult.checks.map((c: any) => (
                  <div key={c.name} className="rounded-lg border border-slate-200 bg-slate-50 p-3.5">
                    <div className="flex items-center justify-between gap-2">
                      <p className="text-xs font-bold text-navy">{c.name}</p>
                      <StatusBadge
                        status={c.passed ? "succeeded" : "failed"}
                        label={c.passed ? "Pass" : "Fail"}
                      />
                    </div>
                    <p className="mt-1.5 text-xs text-slate-600">{c.detail}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Custom Enquiry Test + Webhook Test */}
        <div className="grid gap-6 lg:grid-cols-2">
          <div className="pw-card p-6">
            <h2 className="text-base font-bold text-navy">Custom Enquiry & Concurrency Test</h2>
            <p className="mt-1 text-xs text-slate-500">
              Configure custom request parameters or fire parallel batches against live MongoDB transactions.
            </p>

            <div className="mt-4 space-y-4">
              <div>
                <label className="pw-label">Target Service</label>
                <select
                  className="pw-input"
                  value={selectedServiceId}
                  onChange={(e) => setSelectedServiceId(e.target.value)}
                >
                  {services.length === 0 && <option value="">No services in DB yet</option>}
                  {services.map((s) => (
                    <option key={s.id} value={s.id}>{s.name}</option>
                  ))}
                </select>
              </div>

              <div className="grid gap-3 sm:grid-cols-3">
                <div>
                  <label className="pw-label">Count (1–20)</label>
                  <input
                    type="number"
                    min={1}
                    max={20}
                    className="pw-input"
                    value={customCount}
                    onChange={(e) => setCustomCount(Math.min(20, Math.max(1, Number(e.target.value) || 1)))}
                  />
                </div>
                <div>
                  <label className="pw-label">City</label>
                  <input
                    className="pw-input"
                    value={customCity}
                    onChange={(e) => setCustomCity(e.target.value)}
                    placeholder="Bengaluru"
                  />
                </div>
                <div>
                  <label className="pw-label">Name Prefix</label>
                  <input
                    className="pw-input"
                    value={customPrefix}
                    onChange={(e) => setCustomPrefix(e.target.value)}
                    placeholder="Custom Test"
                  />
                </div>
              </div>

              <div>
                <label className="pw-label">Custom Mobile Number (Optional)</label>
                <input
                  className="pw-input"
                  value={customMobile}
                  onChange={(e) => setCustomMobile(e.target.value)}
                  placeholder="Leave blank for auto-generated numbers, or enter 10 digits"
                />
              </div>

              <label className="flex items-center gap-2 text-xs font-medium text-slate-700">
                <input
                  type="checkbox"
                  checked={includeDuplicates}
                  onChange={(e) => setIncludeDuplicates(e.target.checked)}
                  className="h-4 w-4 rounded border-slate-300"
                />
                Include repeat phone numbers (test duplicate rejection)
              </label>

              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={!!running || services.length === 0}
                  onClick={() => runEnquiryTest(customCount)}
                  className="pw-btn-primary text-xs"
                >
                  {running === `enq-${customCount}` ? "Running..." : `Run Custom (${customCount})`}
                </button>
                {[1, 10, 20].map((n) => (
                  <button
                    key={n}
                    type="button"
                    disabled={!!running || services.length === 0}
                    onClick={() => runEnquiryTest(n)}
                    className="pw-btn-secondary text-xs"
                  >
                    {running === `enq-${n}` ? "Running..." : `Quick ${n}x`}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="pw-card p-6">
            <h2 className="text-base font-bold text-navy">Payment Webhook Simulator</h2>
            <p className="mt-1 text-xs text-slate-500">
              Test signed success, failure, duplicate webhook replay, and bad signature rejection.
            </p>

            <div className="mt-4 space-y-4">
              <div>
                <label className="pw-label">Target Provider</label>
                <select
                  className="pw-input"
                  value={selectedProviderId}
                  onChange={(e) => setSelectedProviderId(e.target.value)}
                >
                  {!(state?.provider_quotas?.length) && <option value="">No providers in DB yet</option>}
                  {(state?.provider_quotas || []).map((q: any) => (
                    <option key={q.id} value={q.id}>
                      {q.provider_code} — {q.business_name} ({q.used_count}/{q.quota_limit})
                    </option>
                  ))}
                </select>
              </div>
              <div className="grid gap-2 sm:grid-cols-2">
                <button
                  type="button"
                  disabled={!!running}
                  onClick={() => runWebhook("success")}
                  className="pw-btn-accent text-xs"
                >
                  {running === "wh-success" ? "Sending..." : "Simulate Success"}
                </button>
                <button
                  type="button"
                  disabled={!!running}
                  onClick={() => runWebhook("failed")}
                  className="pw-btn-secondary text-xs"
                >
                  Simulate Failed
                </button>
                <button
                  type="button"
                  disabled={!!running}
                  onClick={() => runWebhook("duplicate_last")}
                  className="pw-btn-secondary text-xs"
                >
                  Trigger Duplicate Webhook
                </button>
                <button
                  type="button"
                  disabled={!!running}
                  onClick={() => runWebhook("invalid_signature")}
                  className="inline-flex items-center justify-center rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] px-3 py-2 text-xs font-semibold text-[#8F2D27] hover:bg-[#F1DDD9] disabled:opacity-60"
                >
                  Test Invalid Signature
                </button>
              </div>
            </div>
          </div>
        </div>

        <div className="pw-card flex flex-wrap items-center justify-between gap-3 p-4">
          <div className="flex flex-wrap gap-2">
            <button type="button" onClick={retryAllocations} disabled={!!running} className="pw-btn-secondary text-xs">
              {running === "retry-alloc" ? "Retrying..." : `Retry Pending Allocations (${state?.pending_allocations?.length ?? 0})`}
            </button>
            <button type="button" onClick={retryNotifications} disabled={!!running} className="pw-btn-secondary text-xs">
              {running === "retry-notif" ? "Retrying..." : `Retry Failed Notifications (${state?.failed_notifications_count ?? 0})`}
            </button>
          </div>
          <button
            type="button"
            onClick={toggleNotifFailureSim}
            className={`inline-flex items-center rounded-lg border px-3 py-2 text-xs font-semibold transition ${
              state?.simulate_notification_failure
                ? "border-[#D9ABA6] bg-[#F8ECEB] text-[#8F2D27]"
                : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            Simulate Notif Failure: {state?.simulate_notification_failure ? "ON" : "OFF"}
          </button>
        </div>

        {loadResult && (
          <div className="pw-card space-y-5 p-6">
            <h3 className="text-base font-bold text-navy">Latest Run Metrics</h3>
            <div className="grid gap-3 sm:grid-cols-3 lg:grid-cols-6">
              {[
                { label: "Total Requests", value: loadResult.summary.total_requests },
                { label: "Successful Enq.", value: loadResult.summary.successful_enquiries },
                { label: "Duplicates Blocked", value: loadResult.summary.duplicate_submissions },
                { label: "Allocated", value: loadResult.summary.successful_allocations },
                { label: "Pending", value: loadResult.summary.pending_allocations },
                { label: "Errors", value: loadResult.summary.errors },
              ].map((m) => (
                <div key={m.label} className="rounded-lg border border-slate-200 bg-slate-50 p-3">
                  <p className="text-[11px] font-semibold uppercase text-slate-500">{m.label}</p>
                  <p className="mt-1 text-xl font-bold text-navy">{m.value}</p>
                </div>
              ))}
            </div>

            {distEntries.length > 0 && (
              <div>
                <p className="text-xs font-bold uppercase tracking-wide text-slate-500">
                  Provider Distribution (This Run)
                </p>
                <div className="mt-3 space-y-2">
                  {distEntries.map(([code, count]) => (
                    <div key={code} className="flex items-center gap-3 text-xs">
                      <span className="w-10 font-mono font-bold text-navy">{code}</span>
                      <div className="h-4 flex-1 overflow-hidden rounded bg-slate-100">
                        <div
                          className="h-full rounded bg-charcoal transition-all"
                          style={{ width: `${Math.round((count / maxDist) * 100)}%` }}
                        />
                      </div>
                      <span className="w-8 text-right font-bold text-navy">{count}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}

        {webhookResult && (
          <div className="pw-card p-6">
            <h3 className="text-sm font-bold text-navy">
              Webhook Result · Action: {webhookResult.action} (HTTP {webhookResult.http_status})
            </h3>
            <pre className="mt-3 overflow-x-auto rounded-lg bg-navy p-4 text-xs text-slate-100">
              {JSON.stringify(webhookResult, null, 2)}
            </pre>
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-2">
          <div className="pw-card overflow-hidden">
            <div className="border-b border-slate-100 px-5 py-3.5">
              <h3 className="text-sm font-bold text-navy">Live Provider Quotas ({state?.period_key})</h3>
            </div>
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-2.5">Code</th>
                  <th className="px-4 py-2.5">Provider</th>
                  <th className="px-4 py-2.5">Status</th>
                  <th className="px-4 py-2.5">Used / Limit</th>
                  <th className="px-4 py-2.5">Remaining</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {!(state?.provider_quotas?.length) ? (
                  <tr>
                    <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                      No providers in database yet.
                    </td>
                  </tr>
                ) : (
                  state.provider_quotas.map((q: any) => (
                    <tr key={q.id}>
                      <td className="px-4 py-2.5 font-mono font-bold text-navy">{q.provider_code}</td>
                      <td className="px-4 py-2.5 text-slate-700">{q.business_name}</td>
                      <td className="px-4 py-2.5"><StatusBadge status={q.is_active ? "active" : "inactive"} /></td>
                      <td className="px-4 py-2.5 font-semibold text-navy">{q.used_count} / {q.quota_limit}</td>
                      <td className="px-4 py-2.5 font-bold text-taupe">{q.remaining}</td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>

          <div className="pw-card overflow-hidden">
            <div className="border-b border-slate-100 px-5 py-3.5">
              <h3 className="text-sm font-bold text-navy">
                Pending Allocations ({state?.pending_allocations?.length ?? 0})
              </h3>
            </div>
            {!state?.pending_allocations?.length ? (
              <p className="p-8 text-center text-xs text-slate-500">
                No pending enquiries.
              </p>
            ) : (
              <div className="max-h-72 divide-y divide-slate-100 overflow-y-auto">
                {state.pending_allocations.map((e: any) => (
                  <div key={e.id} className="px-5 py-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-bold text-navy">{e.reference_code}</span>
                      <StatusBadge status="pending" />
                    </div>
                    <p className="mt-1 text-slate-600">{e.allocation_reason}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </PortalShell>
  );
}
