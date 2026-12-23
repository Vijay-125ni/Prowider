"use client";

import React, { useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { apiFetch } from "@/lib/api";

export default function AdminSettingsPage() {
  const [form, setForm] = useState({
    default_monthly_quota: 10,
    subscription_amount_inr: 2999,
    simulate_notification_failure: false,
  });
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    apiFetch<{ settings: typeof form }>("/api/admin/settings")
      .then((res) => setForm(res.settings))
      .catch(() => {});
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setMsg("");
    try {
      await apiFetch("/api/admin/settings", {
        method: "PATCH",
        body: JSON.stringify(form),
      });
      setMsg("Settings saved.");
    } catch (err: any) {
      setMsg(err.message || "Failed to save settings.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <PortalShell
      allowedRole="admin"
      pageTitle="Platform Settings"
    >
      <div className="max-w-xl pw-card p-6">
        <form onSubmit={handleSave} className="space-y-5">
          {msg && (
            <div className="rounded-lg border border-[#CBD8C6] bg-[#EEF2EC] px-3.5 py-2.5 text-sm text-taupe">
              {msg}
            </div>
          )}

          <div>
            <label className="pw-label">Default Monthly Lead Quota</label>
            <input
              type="number"
              min={1}
              max={500}
              className="pw-input"
              value={form.default_monthly_quota}
              onChange={(e) => setForm({ ...form, default_monthly_quota: Number(e.target.value) })}
              required
            />
          </div>

          <div>
            <label className="pw-label">Monthly Subscription Price (INR)</label>
            <input
              type="number"
              min={100}
              max={500000}
              className="pw-input"
              value={form.subscription_amount_inr}
              onChange={(e) => setForm({ ...form, subscription_amount_inr: Number(e.target.value) })}
              required
            />
          </div>

          <label className="flex items-start gap-3 rounded-lg border border-slate-200 bg-slate-50 p-4">
            <input
              type="checkbox"
              checked={form.simulate_notification_failure}
              onChange={(e) =>
                setForm({ ...form, simulate_notification_failure: e.target.checked })
              }
              className="mt-1 h-4 w-4 rounded border-slate-300"
            />
            <span className="text-xs text-slate-700">
              <strong className="block text-sm text-navy">Simulate Notification Delivery Failures</strong>
              When turned on, notification delivery logs show failures while lead assignments still stay saved.
            </span>
          </label>

          <button type="submit" disabled={saving} className="pw-btn-primary">
            {saving ? "Saving..." : "Save Settings"}
          </button>
        </form>
      </div>
    </PortalShell>
  );
}
