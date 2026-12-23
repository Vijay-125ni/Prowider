"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { useAuth } from "@/lib/auth-context";
import { getDashboardPath, type UserRole } from "@/lib/types";

export function RoleLoginForm({ role }: { role?: UserRole }) {
  const router = useRouter();
  const { user, loading, login } = useAuth();

  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!loading && user) {
      router.replace(getDashboardPath(user.role));
    }
  }, [user, loading, router]);

  const trimmed = identifier.trim();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (!trimmed || !password) {
      setError("Please enter your email or phone number and password.");
      return;
    }
    setSubmitting(true);
    try {
      const res = await login(trimmed, password);
      router.replace(res.redirect_to || getDashboardPath(res.user.role));
    } catch (err: any) {
      setError(err.message || "Could not sign in. Please check your details.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-brand-bg">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <BrandLogo href="/" />
          <Link
            href="/"
            className="text-sm font-medium text-slate-600 hover:text-navy"
          >
            Back to Home
          </Link>
        </div>
      </header>

      <main className="flex flex-1 items-center justify-center px-4 py-12 ">
        <div className="w-full max-w-md">
          <div className="pw-card p-8 shadow-elevated">

            <h1 className="mt-4 text-2xl font-bold tracking-tight text-navy">
              Sign in to Prowider
            </h1>
          

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              {error && (
                <div className="rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] px-3.5 py-2.5 text-sm text-[#8F2D27]">
                  {error}
                </div>
              )}

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label
                    htmlFor="identifier"
                    className="text-xs font-semibold uppercase tracking-wide text-slate-600"
                  >
                    Email or Phone Number
                  </label>
                  
                </div>
                <input
                  id="identifier"
                  type="text"
                  autoComplete="username"
                  className="pw-input"
                  placeholder="Enter Email or Phone Number"
                  value={identifier}
                  onChange={(e) => setIdentifier(e.target.value)}
                  required
                />
              </div>

              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <label
                    htmlFor="password"
                    className="text-xs font-semibold uppercase tracking-wide text-slate-600"
                  >
                    Password
                  </label>
                  <Link
                    href="/forgot-password"
                    className="text-xs font-semibold text-taupe hover:underline"
                  >
                    Forgot password?
                  </Link>
                </div>
                <div className="relative">
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    className="pw-input pr-16"
                    placeholder="Enter Password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((s) => !s)}
                    className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded px-2 py-1 text-xs font-semibold text-slate-500 hover:bg-slate-100 hover:text-navy"
                  >
                    {showPassword ? "Hide" : "Show"}
                  </button>
                </div>
              </div>

              <button type="submit" disabled={submitting} className="pw-btn-primary w-full">
                {submitting ? "Signing in..." : "Sign In"}
              </button>
            </form>

            {role !== "admin" && (
              <div className="mt-6 space-y-2 border-t border-slate-100 pt-5 text-center text-sm text-slate-600">
                <p>New to Prowider?</p>
                <div className="flex flex-wrap justify-center gap-4 text-xs font-semibold">
                  <Link href="/register/customer" className="text-taupe hover:underline">
                    Create Customer Account
                  </Link>
                  <Link href="/register/provider" className="text-taupe hover:underline">
                    Register as a Provider
                  </Link>
                </div>
              </div>
            )}
          </div>
        </div>
      </main>
    </div>
  );
}
