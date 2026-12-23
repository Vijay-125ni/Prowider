"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { AuthUser } from "@/lib/types";

export default function CustomerRegisterPage() {
  const router = useRouter();
  const { setUser } = useAuth();
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone_number: "",
    password: "",
    confirm_password: "",
  });
  const [showPw, setShowPw] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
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
        "/api/auth/register/customer",
        {
          method: "POST",
          body: JSON.stringify(form),
          skipAuthRefresh: true,
        }
      );
      setUser(res.user);
      router.replace(res.redirect_to || "/customer/dashboard");
    } catch (err: any) {
      setError(err.message || "Could not create account.");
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
        <div className="w-full max-w-md pw-card p-8 shadow-elevated">
        
          <h1 className="mt-4 text-2xl font-bold tracking-tight text-navy">
            Create your account
          </h1>
          

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && (
              <div className="rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] px-3.5 py-2.5 text-sm text-[#8F2D27]">
                {error}
              </div>
            )}

            <div>
              <label className="pw-label">Full Name</label>
              <input
                className="pw-input"
                placeholder="Enter Name"
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                required
              />
            </div>

            <div>
              <label className="pw-label">Email Address</label>
              <input
                type="email"
                className="pw-input"
                placeholder="Enter Email"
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

            <button type="submit" disabled={submitting} className="pw-btn-accent w-full">
              {submitting ? "Creating Account..." : "Create Account"}
            </button>
          </form>

          <p className="mt-5 border-t border-slate-100 pt-4 text-center text-sm text-slate-600">
            Already have an account?{" "}
            <Link href="/login" className="font-semibold text-taupe hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </main>
    </div>
  );
}
