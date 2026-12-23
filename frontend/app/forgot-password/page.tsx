"use client";

import React, { useState } from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { apiFetch } from "@/lib/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<{
    message: string;
    dev_reset_url?: string;
    dev_reset_token?: string;
  } | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const res = await apiFetch<typeof result>("/api/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
        skipAuthRefresh: true,
      });
      setResult(res);
    } catch (err: any) {
      setError(err.message || "Could not process password reset request.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-screen flex-col bg-brand-bg">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <BrandLogo href="/" />
          <Link href="/login" className="text-sm font-medium text-slate-600 hover:text-navy">
            Back to Sign In
          </Link>
        </div>
      </header>
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <div className="w-full max-w-md pw-card p-8 shadow-elevated">
          <h1 className="text-2xl font-bold text-navy">Reset your password</h1>
          <p className="mt-1.5 text-sm text-slate-500">
            Enter your registered email address to get a password reset link.
          </p>

          <form onSubmit={handleSubmit} className="mt-6 space-y-4">
            {error && (
              <div className="rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] px-3.5 py-2.5 text-sm text-[#8F2D27]">
                {error}
              </div>
            )}
            {result && (
              <div className="space-y-2 rounded-lg border border-[#CBD8C6] bg-[#EEF2EC] p-3.5 text-sm text-[#2F5238]">
                <p>{result.message}</p>
                {result.dev_reset_url && (
                  <div className="rounded bg-white p-2.5 text-xs text-slate-700">
                    <p className="font-semibold text-navy">Development Reset Link:</p>
                    <Link
                      href={result.dev_reset_url}
                      className="mt-1 block break-all font-mono text-taupe hover:underline"
                    >
                      {result.dev_reset_url}
                    </Link>
                  </div>
                )}
              </div>
            )}
            <div>
              <label className="pw-label">Email Address</label>
              <input
                type="email"
                className="pw-input"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>
            <button type="submit" disabled={loading} className="pw-btn-primary w-full">
              {loading ? "Sending..." : "Send Reset Link"}
            </button>
          </form>
        </div>
      </main>
    </div>
  );
}
