"use client";

import React, { useEffect, useState } from "react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { formatDateTime } from "@/lib/types";

export function ProfileView() {
  const { user, setUser } = useAuth();
  const [fullName, setFullName] = useState("");
  const [phone, setPhone] = useState("");
  const [businessName, setBusinessName] = useState("");
  const [city, setCity] = useState("");
  const [businessInfo, setBusinessInfo] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState("");
  const [errMsg, setErrMsg] = useState("");

  useEffect(() => {
    if (!user) return;
    setFullName(user.full_name || "");
    setPhone(user.phone_number || "");
    if (user.provider_profile) {
      setBusinessName(user.provider_profile.business_name || "");
      setCity(user.provider_profile.city || "");
      setBusinessInfo(user.provider_profile.business_info || "");
    }
  }, [user]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setSavedMsg("");
    setErrMsg("");
    try {
      const payload: Record<string, string> = {
        full_name: fullName,
        phone_number: phone,
      };
      if (user?.role === "provider") {
        payload.business_name = businessName;
        payload.city = city;
        payload.business_info = businessInfo;
      }
      const res = await apiFetch<{ user: typeof user }>("/api/auth/me", {
        method: "PATCH",
        body: JSON.stringify(payload),
      });
      if (res.user) setUser(res.user);
      setSavedMsg("Profile saved.");
    } catch (err: any) {
      setErrMsg(err.message || "Could not update profile.");
    } finally {
      setSaving(false);
    }
  };

  if (!user) return null;

  return (
    <div className="max-w-2xl space-y-6">
      <div className="pw-card p-6">
        <h2 className="text-base font-bold text-navy">Account Details</h2>
        <p className="mt-0.5 text-xs text-slate-500">
          Account type: <strong className="uppercase">{user.role}</strong> · Joined{" "}
          {formatDateTime(user.created_at)}
        </p>

        <form onSubmit={handleSave} className="mt-6 space-y-4">
          {savedMsg && (
            <div className="rounded-lg border border-[#CBD8C6] bg-[#EEF2EC] px-3.5 py-2.5 text-sm text-taupe">
              {savedMsg}
            </div>
          )}
          {errMsg && (
            <div className="rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] px-3.5 py-2.5 text-sm text-[#8F2D27]">
              {errMsg}
            </div>
          )}

          <div>
            <label className="pw-label">Email Address (Read-only)</label>
            <input className="pw-input" value={user.email} disabled />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="pw-label">
                {user.role === "provider" ? "Owner / Contact Name" : "Full Name"}
              </label>
              <input
                className="pw-input"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
            </div>
            <div>
              <label className="pw-label">Phone Number</label>
              <input
                className="pw-input"
                value={phone}
                onChange={(e) => setPhone(e.target.value)}
                required
              />
            </div>
          </div>

          {user.role === "provider" && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="pw-label">Business Name</label>
                  <input
                    className="pw-input"
                    value={businessName}
                    onChange={(e) => setBusinessName(e.target.value)}
                    required
                  />
                </div>
                <div>
                  <label className="pw-label">City</label>
                  <input
                    className="pw-input"
                    value={city}
                    onChange={(e) => setCity(e.target.value)}
                    required
                  />
                </div>
              </div>
              <div>
                <label className="pw-label">About Your Business</label>
                <textarea
                  className="pw-input min-h-[96px]"
                  value={businessInfo}
                  onChange={(e) => setBusinessInfo(e.target.value)}
                />
              </div>
            </>
          )}

          <div className="pt-2">
            <button type="submit" disabled={saving} className="pw-btn-primary">
              {saving ? "Saving..." : "Save Changes"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
