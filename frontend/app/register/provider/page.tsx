"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { AuthUser, ServiceItem } from "@/lib/types";

export default function ProviderRegisterPage() {
  const router = useRouter();
  const { setUser } = useAuth();
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [form, setForm] = useState({
    business_name: "",
    owner_name: "",
    email: "",
    phone_number: "",
    password: "",
    confirm_password: "",
    city: "",
    business_info: "",
    service_ids: [] as string[],
  });
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    apiFetch<{ services: ServiceItem[] }>("/api/public/services", { skipAuthRefresh: true })
      .then((res) => setServices(res.services || []))
      .catch(() => setServices([]));
  }, []);

  const toggleService = (id: string) => {
    setForm((prev) => ({
      ...prev,
      service_ids: prev.service_ids.includes(id)
        ? prev.service_ids.filter((s) => s !== id)
        : [...prev.service_ids, id],
    }));
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (form.service_ids.length === 0) {
      setError("Please choose at least one service you offer.");
      return;
    }
    if (form.password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (form.password !== form.confirm_password) {
      setError("Passwords do not match.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiFetch<{ user: AuthUser; redirect_to: string }>(
        "/api/auth/register/provider",
        {
          method: "POST",
          body: JSON.stringify(form),
          skipAuthRefresh: true,
        }
      );
      setUser(res.user);
      router.replace(res.redirect_to || "/provider/dashboard");
    } catch (err: any) {
      setError(err.message || "Could not create provider account.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-brand-bg">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <BrandLogo href="/" />
          <Link href="/login" className="text-sm font-medium text-slate-600 hover:text-navy">
            Log in
          </Link>
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-10">
        <div className="w-full max-w-xl pw-card p-8 shadow-elevated">
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-navy">
            Register your business
          </h1>
          

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && (
              <div className="rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] px-3.5 py-2.5 text-sm text-[#8F2D27]">
                {error}
              </div>
            )}

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="pw-label">Business Name</label>
                <input
                  className="pw-input"
                  placeholder="Name of your Business"
                  value={form.business_name}
                  onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                  required
                />
              </div>
              <div>
                <label className="pw-label">Owner / Contact Name</label>
                <input
                  className="pw-input"
                  placeholder="Enter Name"
                  value={form.owner_name}
                  onChange={(e) => setForm({ ...form, owner_name: e.target.value })}
                  required
                />
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="pw-label">Business Email</label>
                <input
                  type="email"
                  className="pw-input"
                  placeholder="Enter Business Email"
                  value={form.email}
                  onChange={(e) => setForm({ ...form, email: e.target.value })}
                  required
                />
              </div>
              <div>
                <label className="pw-label">Phone Number</label>
                <input
                  type="tel"
                  className="pw-input"
                  placeholder="Enter Phone Number"
                  value={form.phone_number}
                  onChange={(e) => setForm({ ...form, phone_number: e.target.value })}
                  required
                />
              </div>
            </div>

            <div>
              <label className="pw-label">City</label>
              <input
                className="pw-input"
                placeholder="Enter Location"
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                required
              />
            </div>

            <div>
              <label className="pw-label">Services You Offer</label>
              <div className="grid gap-2 sm:grid-cols-2">
                {services.length > 0 ? (
                  services.map((svc) => {
                    const checked = form.service_ids.includes(svc.id);
                    return (
                      <label
                        key={svc.id}
                        className={`flex cursor-pointer items-center gap-2.5 rounded-lg border px-3 py-2.5 text-sm transition ${
                          checked
                            ? "border-charcoal bg-sand-soft text-charcoal"
                            : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                        }`}
                      >
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleService(svc.id)}
                          className="h-4 w-4 rounded border-slate-300 text-[#3F6248] focus:ring-sand"
                        />
                        <span className="font-medium leading-tight">{svc.name}</span>
                      </label>
                    );
                  })
                ) : (
                  <p className="col-span-full text-xs text-[#7A612E]">
                    Could not load services right now.
                  </p>
                )}
              </div>
            </div>

            <div>
              <label className="pw-label">About Your Business</label>
              <textarea
                className="pw-input min-h-[84px]"
                placeholder="Tell customers about your experience and services..."
                value={form.business_info}
                onChange={(e) => setForm({ ...form, business_info: e.target.value })}
              />
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="pw-label">Password</label>
                <div className="relative">
                  <input
                    type={showPw ? "text" : "password"}
                    className="pw-input pr-16"
                    placeholder="At least 8 characters"
                    value={form.password}
                    onChange={(e) => setForm({ ...form, password: e.target.value })}
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw((s) => !s)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-navy"
                  >
                    {showPw ? "Hide" : "Show"}
                  </button>
                </div>
              </div>
              <div>
                <label className="pw-label">Confirm Password</label>
                <input
                  type={showPw ? "text" : "password"}
                  className="pw-input"
                  placeholder="Enter password again"
                  value={form.confirm_password}
                  onChange={(e) => setForm({ ...form, confirm_password: e.target.value })}
                  required
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={submitting}
              className="inline-flex w-full items-center justify-center rounded-lg bg-charcoal px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-taupe disabled:opacity-60"
            >
              {submitting ? "Creating Account..." : "Register as Service Provider"}
            </button>
          </form>

          <p className="mt-5 border-t border-slate-100 pt-4 text-center text-sm text-slate-600">
            Already registered?{" "}
            <Link href="/login" className="font-semibold text-taupe hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
