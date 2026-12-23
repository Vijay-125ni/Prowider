"use client";

import React, { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { apiFetch } from "@/lib/api";

function ResetPasswordInner() {
  const params = useSearchParams();
  const [token, setToken] = useState(params.get("token") || "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [done, setDone] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      await apiFetch("/api/auth/reset-password", {
        method: "POST",
        body: JSON.stringify({
          token: token.trim(),
          new_password: newPassword,
          confirm_password: confirmPassword,
        }),
        skipAuthRefresh: true,
      });
      setDone(true);
    } catch (err: any) {
      setError(err.message || "Password reset failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="w-full max-w-md pw-card p-8 shadow-elevated">
      <h1 className="text-2xl font-bold text-navy">Set a new password</h1>
      <p className="mt-1.5 text-sm text-slate-500">
        All active sessions will be signed out after updating your password.
      </p>
      {done ? (
        <div className="mt-6 space-y-4">
          <div className="rounded-lg border border-[#CBD8C6] bg-[#EEF2EC] p-4 text-sm text-[#2F5238]">
            Your password has been updated. You can now sign in with your new password.
          </div>
          <Link href="/login" className="pw-btn-primary w-full">
            Go to Sign In
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          {error && (
            <div className="rounded-lg border border-[#E4C5C2] bg-[#F8ECEB] px-3.5 py-2.5 text-sm text-[#8F2D27]">
              {error}
            </div>
          )}
          <div>
            <label className="pw-label">Reset Token</label>
            <input
              className="pw-input font-mono text-xs"
              value={token}
              onChange={(e) => setToken(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="pw-label">New Password</label>
            <input
              type="password"
              className="pw-input"
              placeholder="At least 8 characters"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              required
            />
          </div>
          <div>
            <label className="pw-label">Confirm New Password</label>
            <input
              type="password"
              className="pw-input"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              required
            />
          </div>
          <button type="submit" disabled={loading} className="pw-btn-primary w-full">
            {loading ? "Updating..." : "Update Password"}
          </button>
        </form>
      )}
    </div>
  );
}

export default function ResetPasswordPage() {
  return (
    <div className="flex min-h-screen flex-col bg-brand-bg">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <BrandLogo href="/" />
        </div>
      </header>
      <main className="flex flex-1 items-center justify-center px-4 py-12">
        <Suspense fallback={<div className="text-sm text-slate-500">Loading...</div>}>
          <ResetPasswordInner />
        </Suspense>
      </main>
    </div>
  );
}
