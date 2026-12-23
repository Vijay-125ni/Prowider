"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { useAuth } from "@/lib/auth-context";
import { getDashboardPath } from "@/lib/types";

const OPTIONS = [
  {
    key: "customer",
    title: "Customer",
    description:
      "Request a service and get matched with trusted local providers.",
    loginHref: "/login",
    registerHref: "/register/customer",
    border: "hover:border-charcoal",
    badge: "bg-sand-soft text-charcoal border-sand",
  },
  {
    key: "provider",
    title: "Service Provider",
    description:
      "Receive customer job requests, track your monthly limit, and manage your plan.",
    loginHref: "/login",
    registerHref: "/register/provider",
    border: "hover:border-taupe",
    badge: "bg-[#EEF2EC] text-[#2F5238] border-[#CBD8C6]",
  },
  {
    key: "admin",
    title: "Administrator",
    description:
      "Manage providers, services, requests, payments, and platform settings.",
    loginHref: "/login",
    registerHref: null,
    border: "hover:border-stonewarm",
    badge: "bg-slate-100 text-taupe border-slate-300",
  },
];

export default function SelectRolePage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && user) {
      router.replace(getDashboardPath(user.role));
    }
  }, [user, loading, router]);

  return (
    <div className="flex min-h-screen flex-col bg-brand-bg">
      <header className="border-b border-slate-200/80 bg-white">
        <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4 sm:px-6">
          <BrandLogo href="/" />
          <Link href="/" className="text-sm font-medium text-slate-600 hover:text-navy">
            Back to Home
          </Link>
        </div>
      </header>

      <main className="mx-auto flex w-full max-w-6xl flex-1 flex-col justify-center px-4 py-12 sm:px-6">
        <div className="mx-auto max-w-2xl text-center">
          <p className="text-xs font-bold uppercase tracking-wider text-taupe">
            Get Started
          </p>
          <h1 className="mt-2 text-3xl font-bold tracking-tight text-navy sm:text-4xl">
            Already have an account?
          </h1>
          <p className="mt-3 text-sm text-slate-600 sm:text-base">
            You don&apos;t need to pick a role to sign in — just enter your email or
            phone number and we detect your account automatically. Or choose an option
            below to create a new account.
          </p>
          <div className="mt-6">
            <Link href="/login" className="pw-btn-primary px-6 py-3">
              Go to Login
            </Link>
          </div>
        </div>

        <div className="mt-12 grid gap-6 md:grid-cols-3">
          {OPTIONS.map((r) => (
            <div
              key={r.key}
              className={`pw-card flex flex-col justify-between p-6 transition hover:shadow-elevated ${r.border}`}
            >
              <div>
                <span className={`inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold ${r.badge}`}>
                  {r.title}
                </span>
                <h2 className="mt-4 text-xl font-bold text-navy">{r.title}</h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  {r.description}
                </p>
              </div>
              <div className="mt-6 space-y-2">
                {r.registerHref ? (
                  <Link href={r.registerHref} className="pw-btn-primary w-full">
                    Sign Up as {r.title}
                  </Link>
                ) : (
                  <Link href="/login" className="pw-btn-secondary w-full">
                    Admin Sign In
                  </Link>
                )}
              </div>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}
