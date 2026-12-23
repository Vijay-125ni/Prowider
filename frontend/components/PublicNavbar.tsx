"use client";

import React from "react";
import Link from "next/link";
import { BrandLogo } from "@/components/BrandLogo";
import { useAuth } from "@/lib/auth-context";
import { getDashboardPath } from "@/lib/types";

export function PublicNavbar() {
  const { user, loading } = useAuth();

  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/80 bg-white/95 backdrop-blur">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
        <BrandLogo href="/" />
        <nav className="hidden items-center gap-7 text-sm font-medium text-slate-600 md:flex">
          <Link href="/#how-it-works" className="transition hover:text-navy">
            How it works
          </Link>
          <Link href="/#services" className="transition hover:text-navy">
            Services
          </Link>
          <Link href="/#benefits" className="transition hover:text-navy">
            Why Prowider
          </Link>
          <Link href="/#become-provider" className="transition hover:text-navy">
            Join as a Pro
          </Link>
        </nav>
        <div className="flex items-center gap-2.5">
          {!loading && user ? (
            <Link href={getDashboardPath(user.role)} className="pw-btn-primary">
              Open Dashboard
            </Link>
          ) : (
            <>
              <Link
                href="/login"
                className="hidden rounded-lg px-3.5 py-2 text-sm font-semibold text-navy transition hover:bg-slate-100 sm:inline-flex"
              >
                Log in
              </Link>
              <Link href="/login" className="pw-btn-primary">
                Get Started
              </Link>
            </>
          )}
        </div>
      </div>
    </header>
  );
}
