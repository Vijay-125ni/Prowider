"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { PublicNavbar } from "@/components/PublicNavbar";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { getDashboardPath, type ServiceItem } from "@/lib/types";

export default function LandingPage() {
  const { user, loading } = useAuth();
  const router = useRouter();
  const [services, setServices] = useState<ServiceItem[]>([]);
  const [overview, setOverview] = useState<{
    active_services: number;
    verified_providers: number;
    enquiries_matched: number;
  } | null>(null);

  useEffect(() => {
    if (!loading && user) {
      router.replace(getDashboardPath(user.role));
    }
  }, [user, loading, router]);

  useEffect(() => {
    apiFetch<{ services: ServiceItem[] }>("/api/public/services", { skipAuthRefresh: true })
      .then((res) => setServices(res.services || []))
      .catch(() => setServices([]));
    apiFetch<typeof overview>("/api/public/overview", { skipAuthRefresh: true })
      .then((res) => setOverview(res))
      .catch(() => setOverview(null));
  }, []);

  return (
    <div className="min-h-screen bg-brand-bg text-navy">
      <PublicNavbar />

      {/* Hero Section */}
      <section className="relative overflow-hidden border-b border-slate-200/80 bg-white">
        <div className="mx-auto grid max-w-7xl gap-12 px-4 py-16 sm:px-6 lg:grid-cols-12 lg:items-center lg:px-8 lg:py-24">
          <div className="lg:col-span-7">
            
            <h1 className="mt-5 text-4xl font-bold tracking-tight text-navy sm:text-5xl lg:text-[3.3rem] lg:leading-[1.1]">
              One simple request.{" "}
              <span className="text-taupe">Trusted local pros</span> ready to help.
            </h1>
            <p className="mt-5 max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg">
              Need a plumber, electrician, or home maintenance expert? Tell us what
              you need once. Prowider quickly shares your request with verified
              local service providers so you get fast, fair quotes without endless phone calls.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link href="/login" className="pw-btn-primary px-6 py-3 text-sm">
                Get Started
              </Link>
              <Link href="/register/provider" className="pw-btn-secondary px-6 py-3 text-sm">
                Join as a Service Provider
              </Link>
            </div>

            <div className="mt-10 grid max-w-xl grid-cols-3 gap-6 border-t border-slate-200 pt-6">
              <div>
                <p className="text-2xl font-bold text-navy">
                  {overview ? overview.active_services : "—"}
                </p>
                <p className="text-xs font-medium text-slate-500">Active services</p>
              </div>
              <div>
                <p className="text-2xl font-bold text-navy">
                  {overview ? overview.verified_providers : "—"}
                </p>
                <p className="text-xs font-medium text-slate-500">Active pros</p>
              </div>
              <div>
                <p className="text-2xl font-bold text-navy">
                  {overview ? overview.enquiries_matched : "—"}
                </p>
                <p className="text-xs font-medium text-slate-500">Requests matched</p>
              </div>
            </div>
          </div>

          <div className="lg:col-span-5">
            <div className="rounded-2xl border border-slate-200 bg-navy p-6 text-white shadow-elevated">
              <div className="border-b border-white/10 pb-4">
                <p className="text-xs font-semibold uppercase tracking-wider text-sand">
                  Simple Process
                </p>
                <p className="mt-0.5 text-lg font-bold">From request to help in minutes</p>
              </div>
              <div className="mt-5 space-y-3">
                {[
                  {
                    
                    title: "1. Tell us what you need",
                    desc: "Pick a service, enter your city, and add a short note about the job.",
                  },
                  {
                    title: "2. We match you with trusted pros",
                    desc: "Your request goes directly to verified active providers who can take on the work.",
                  },
                  {
                    title: "3. No repeat submissions",
                    desc: "The same phone number cannot send the same service request twice.",
                  },
                  {
                    title: "4. Get instant updates",
                    desc: "See the status of your request right away inside your account.",
                  },
                ].map((item) => (
                  <div
                    key={item.title}
                    className="flex gap-3.5 rounded-xl border border-white/10 bg-white/5 p-3.5"
                  >
                    
                    <div>
                      <p className="text-sm font-semibold text-white">{item.title}</p>
                      <p className="mt-0.5 text-xs text-slate-300">{item.desc}</p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section id="how-it-works" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="max-w-2xl">
          
          <h2 className="mt-2 text-3xl font-bold tracking-tight text-navy">
            Easy for customers. Fair for service providers.
          </h2>
        </div>
        <div className="mt-10 grid gap-6 md:grid-cols-3">
          {[
            {
              step: "Step 1",
              title: "Sign in with email or phone",
              desc: "One simple login page. Just type your email or phone number and password — we take you straight to the right account.",
            },
            {
              step: "Step 2",
              title: "Share your job details",
              desc: "Choose the service you need and write a quick description. We send it automatically to available experts.",
            },
            {
              step: "Step 3",
              title: "Get connected fast",
              desc: "Providers receive your request immediately so they can reach out, discuss the work, and help you get it done.",
            },
          ].map((card) => (
            <div key={card.title} className="pw-card p-6">
              <span className="inline-block rounded-full bg-sand-soft px-2.5 py-0.5 text-xs font-bold text-charcoal">
                {card.step}
              </span>
              <h3 className="mt-3 text-base font-bold text-navy">{card.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{card.desc}</p>
            </div>
          ))}
        </div>
      </section>

      {/* Available Service Categories */}
      <section id="services" className="border-y border-slate-200/80 bg-white py-16">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              
              <h2 className="mt-2 text-3xl font-bold tracking-tight text-navy">
                What can we help you with today?
              </h2>
            </div>
            <Link href="/register/customer" className="text-sm font-semibold text-taupe hover:underline">
              Request a service
            </Link>
          </div>

          <div className="mt-10 grid gap-6 md:grid-cols-3">
            {services.length > 0 ? (
              services.map((svc) => (
                <div key={svc.id} className="pw-card flex flex-col justify-between p-6 transition hover:shadow-elevated">
                  <div>
                    <span className="inline-block rounded-full bg-[#EEF2EC] px-2.5 py-0.5 text-xs font-semibold text-[#2F5238]">
                      {svc.mapped_provider_count ?? 0} available pros
                    </span>
                    <h3 className="mt-4 text-lg font-bold text-navy">{svc.name}</h3>
                    <p className="mt-2 text-sm text-slate-600">{svc.description}</p>
                  </div>
                  <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-4 text-xs text-slate-500">
                    <span>Verified local pros</span>
                    <Link href="/register/customer" className="font-semibold text-taupe hover:underline">
                      Get help
                    </Link>
                  </div>
                </div>
              ))
            ) : (
              <div className="pw-card col-span-full p-8 text-center text-sm text-slate-500">
                No active services found in the database yet. Administrators can create services in the Admin Console.
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Benefits: Customer & Provider */}
      <section id="benefits" className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8">
        <div className="grid gap-8 lg:grid-cols-2">
          <div className="pw-card p-8">
          
            <h3 className="mt-4 text-2xl font-bold text-navy">
              Save time and find reliable help without stress
            </h3>
            <ul className="mt-6 list-disc space-y-3 pl-5 text-sm text-slate-600">
              <li>Send your job details once and reach trusted local providers.</li>
              <li>No duplicate requests for the same phone number and service.</li>
              <li>Track every request clearly from your own dashboard.</li>
              <li>Request different kinds of services whenever you need them.</li>
            </ul>
            <Link href="/register/customer" className="pw-btn-accent mt-7">
              Create Customer Account
            </Link>
          </div>

          <div className="pw-card p-8">
          
            <h3 className="mt-4 text-2xl font-bold text-navy">
              Get steady, fair customer leads every month
            </h3>
            <ul className="mt-6 list-disc space-y-3 pl-5 text-sm text-slate-600">
              <li>Fair turn-by-turn lead sharing among active providers.</li>
              <li>Clear monthly limit so you only receive the leads in your plan.</li>
              <li>Instant updates on your screen whenever a new job arrives.</li>
              <li>Your assigned leads stay private to your business account.</li>
            </ul>
            <Link href="/login" className="pw-btn-primary mt-7">
              Open Your Account
            </Link>
          </div>
        </div>
      </section>

      {/* Become a Provider CTA */}
      <section id="become-provider" className="mx-auto max-w-7xl px-4 pb-20 sm:px-6 lg:px-8">
        <div className="overflow-hidden rounded-2xl bg-navy px-8 py-12 text-white shadow-elevated sm:px-12 sm:py-14">
          <div className="flex flex-col justify-between gap-8 lg:flex-row lg:items-center">
            <div className="max-w-2xl">
              <p className="text-xs font-bold uppercase tracking-wider text-sand">
                Grow Your Business
              </p>
              <h2 className="mt-2 text-3xl font-bold tracking-tight">
                Want more local customers calling your business?
              </h2>
              <p className="mt-3 text-sm leading-relaxed text-slate-300 sm:text-base">
                Sign up with your business details, pick the services you offer,
                and start receiving real customer requests straight to your dashboard.
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap gap-3">
              <Link href="/register/provider" className="pw-btn-accent px-6 py-3">
                Join as a Provider
              </Link>
              <Link
                href="/login"
                className="inline-flex items-center justify-center rounded-lg border border-white/25 px-6 py-3 text-sm font-semibold text-white transition hover:bg-white/10"
              >
                Log in
              </Link>
            </div>
          </div>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-white py-8">
        <div className="mx-auto flex max-w-7xl flex-col items-center justify-between gap-4 px-4 sm:flex-row sm:px-6 lg:px-8">
          <BrandLogo href="/" size="sm" />
          <p className="text-xs text-slate-500">
            © {new Date().getFullYear()} Prowider. All rights reserved.
          </p>
          <div className="flex gap-5 text-xs font-medium text-slate-500">
            <Link href="/login" className="hover:text-navy">Log in</Link>
            <Link href="/register/customer" className="hover:text-navy">Customer Signup</Link>
            <Link href="/register/provider" className="hover:text-navy">Provider Signup</Link>
          </div>
        </div>
      </footer>
    </div>
  );
}
