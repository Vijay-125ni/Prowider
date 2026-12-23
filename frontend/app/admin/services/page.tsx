"use client";

import React, { useCallback, useEffect, useState } from "react";
import { PortalShell } from "@/components/PortalShell";
import { StatusBadge } from "@/components/StatusBadge";
import { apiFetch } from "@/lib/api";
import type { ServiceItem } from "@/lib/types";

export default function AdminServicesPage() {
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [editing, setEditing] = useState<ServiceItem | null>(null);
  const [form, setForm] = useState({ name: "", description: "", required_providers: 3, icon: "wrench" });
  const [feedback, setFeedback] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{ services: ServiceItem[] }>("/api/admin/services");
      setServices(res.services || []);
    } catch {
      setServices([]);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setFeedback("");
    try {
      await apiFetch("/api/admin/services", { method: "POST", body: JSON.stringify(form) });
      setShowCreate(false);
      setForm({ name: "", description: "", required_providers: 3, icon: "wrench" });
      setFeedback("New service category created.");
      await load();
    } catch (err: any) {
      setFeedback(err.message || "Create failed.");
    }
  };

  const handleUpdate = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    setFeedback("");
    try {
      await apiFetch(`/api/admin/services/${editing.id}`, {
        method: "PATCH",
        body: JSON.stringify(form),
      });
      setEditing(null);
      setFeedback("Service category updated.");
      await load();
    } catch (err: any) {
      setFeedback(err.message || "Update failed.");
    }
  };

  const toggleActive = async (svc: ServiceItem) => {
    try {
      await apiFetch(`/api/admin/services/${svc.id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active: !svc.is_active }),
      });
      await load();
    } catch (err: any) {
      setFeedback(err.message || "Failed to toggle service.");
    }
  };

  return (
    <PortalShell
      allowedRole="admin"
      pageTitle="Service Categories"
    >
      <div className="space-y-4">
        <div className="flex items-center justify-between gap-3">
          {feedback ? (
            <span className="rounded-lg border border-sand bg-sand-soft px-3 py-1.5 text-xs font-semibold text-charcoal">
              {feedback}
            </span>
          ) : (
            <span />
          )}
          <button
            type="button"
            onClick={() => {
              setForm({ name: "", description: "", required_providers: 3, icon: "wrench" });
              setShowCreate(true);
            }}
            className="pw-btn-primary"
          >
            Add Service
          </button>
        </div>

        {loading ? (
          <div className="pw-card p-8 text-sm text-slate-500">Loading services...</div>
        ) : (
          <div className="grid gap-5 lg:grid-cols-3">
            {services.map((svc) => (
              <div key={svc.id} className="pw-card flex flex-col justify-between p-6">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs font-bold text-slate-700">
                      {svc.code}
                    </span>
                    <StatusBadge status={svc.is_active ? "active" : "inactive"} />
                  </div>
                  <h3 className="mt-3 text-lg font-bold text-navy">{svc.name}</h3>
                  <p className="mt-1.5 text-xs text-slate-600">{svc.description}</p>

                  <div className="mt-4 space-y-2.5 border-t border-slate-100 pt-4 text-xs">
                    <div>
                      <p className="font-bold uppercase tracking-wide text-slate-500">Mandatory</p>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {svc.mandatory_providers?.length ? (
                          svc.mandatory_providers.map((p) => (
                            <span key={p.provider_id} className="rounded-full border border-sand-deep/60 bg-sand-soft px-2 py-0.5 font-semibold text-charcoal">
                              {p.provider_code}
                            </span>
                          ))
                        ) : (
                          <span className="text-slate-400">None</span>
                        )}
                      </div>
                    </div>
                    <div>
                      <p className="font-bold uppercase tracking-wide text-slate-500">Optional Pool</p>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {svc.optional_providers?.length ? (
                          svc.optional_providers.map((p) => (
                            <span key={p.provider_id} className="rounded-full border border-slate-300 bg-slate-100 px-2 py-0.5 font-semibold text-taupe">
                              {p.provider_code}
                            </span>
                          ))
                        ) : (
                          <span className="text-slate-400">None</span>
                        )}
                      </div>
                    </div>
                    <div className="flex justify-between rounded-lg bg-slate-50 p-2.5 text-slate-600">
                      <span>Last: <strong className="font-mono text-navy">{svc.rotation?.last_provider_code || "—"}</strong></span>
                      <span>Rounds: <strong className="text-navy">{svc.rotation?.round_count ?? 0}</strong></span>
                      <span>Enquiries: <strong className="text-navy">{svc.total_enquiries ?? 0}</strong></span>
                    </div>
                  </div>
                </div>

                <div className="mt-5 flex gap-2 border-t border-slate-100 pt-4">
                  <button
                    type="button"
                    onClick={() => {
                      setEditing(svc);
                      setForm({
                        name: svc.name,
                        description: svc.description,
                        required_providers: svc.required_providers,
                        icon: svc.icon,
                      });
                    }}
                    className="pw-btn-secondary flex-1 py-1.5 text-xs"
                  >
                    Edit
                  </button>
                  <button
                    type="button"
                    onClick={() => toggleActive(svc)}
                    className="pw-btn-secondary flex-1 py-1.5 text-xs"
                  >
                    {svc.is_active ? "Deactivate" : "Activate"}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        {(showCreate || editing) && (
          <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy/50 p-4 backdrop-blur-sm">
            <div className="w-full max-w-md pw-card p-6 shadow-elevated">
              <div className="flex items-center justify-between">
                <h3 className="text-lg font-bold text-navy">
                  {editing ? "Edit Service Category" : "New Service Category"}
                </h3>
                <button
                  type="button"
                  onClick={() => {
                    setShowCreate(false);
                    setEditing(null);
                  }}
                  className="rounded border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-600 hover:bg-slate-50"
                >
                  Close
                </button>
              </div>
              <form onSubmit={editing ? handleUpdate : handleCreate} className="mt-4 space-y-4">
                <div>
                  <label className="pw-label">Service Name</label>
                  <input
                    className="pw-input"
                    value={form.name}
                    onChange={(e) => setForm({ ...form, name: e.target.value })}
                    required
                  />
                </div>
                <div>
                  <label className="pw-label">Description</label>
                  <textarea
                    className="pw-input min-h-[80px]"
                    value={form.description}
                    onChange={(e) => setForm({ ...form, description: e.target.value })}
                  />
                </div>
                <div>
                  <label className="pw-label">Required Providers</label>
                  <input
                    type="number"
                    min={1}
                    max={10}
                    className="pw-input"
                    value={form.required_providers}
                    onChange={(e) => setForm({ ...form, required_providers: Number(e.target.value) })}
                    required
                  />
                </div>
                <div className="flex justify-end gap-2 pt-2">
                  <button
                    type="button"
                    onClick={() => {
                      setShowCreate(false);
                      setEditing(null);
                    }}
                    className="pw-btn-secondary"
                  >
                    Cancel
                  </button>
                  <button type="submit" className="pw-btn-primary">
                    {editing ? "Save" : "Create"}
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </div>
    </PortalShell>
  );
}
