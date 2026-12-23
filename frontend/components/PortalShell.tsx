"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { BrandLogo } from "@/components/BrandLogo";
import { useAuth } from "@/lib/auth-context";
import { useRealtime } from "@/lib/realtime-context";
import { formatDateTime, getDashboardPath, type UserRole } from "@/lib/types";

interface NavItem {
  label: string;
  href: string;
}

const NAV_BY_ROLE: Record<UserRole, NavItem[]> = {
  customer: [
    { label: "Dashboard", href: "/customer/dashboard" },
    { label: "Request Service", href: "/customer/request-service" },
    { label: "My Enquiries", href: "/customer/enquiries" },
    { label: "Notifications", href: "/customer/notifications" },
    { label: "Profile", href: "/customer/profile" },
  ],
  provider: [
    { label: "Dashboard", href: "/provider/dashboard" },
    { label: "My Leads", href: "/provider/leads" },
    { label: "Subscription", href: "/provider/subscription" },
    { label: "Notifications", href: "/provider/notifications" },
    { label: "Profile", href: "/provider/profile" },
  ],
  admin: [
    { label: "Dashboard", href: "/admin/dashboard" },
    { label: "Providers", href: "/admin/providers" },
    { label: "Services", href: "/admin/services" },
    { label: "Leads", href: "/admin/leads" },
    { label: "Subscriptions", href: "/admin/subscriptions" },
    { label: "Notifications", href: "/admin/notifications" },
    { label: "Test Tools", href: "/admin/test-tools" },
    { label: "Settings", href: "/admin/settings" },
  ],
};

const ROLE_META: Record<UserRole, { label: string; badge: string }> = {
  customer: {
    label: "Customer Portal",
    badge: "bg-sand/15 text-sand border-sand/30",
  },
  provider: {
    label: "Provider Portal",
    badge: "bg-white/10 text-sand border-white/25",
  },
  admin: {
    label: "Admin Console",
    badge: "bg-taupe/40 text-sand border-sand/30",
  },
};

export function PortalShell({
  allowedRole,
  pageTitle,
  pageSubtitle,
  children,
}: {
  allowedRole: UserRole;
  pageTitle: string;
  pageSubtitle?: string;
  children: React.ReactNode;
}) {
  const { user, loading, logout } = useAuth();
  const {
    connected,
    notifications,
    unreadCount,
    markAsRead,
    markAllRead,
    desktopEnabled,
    desktopPermission,
    toggleDesktopNotifications,
  } = useRealtime();
  const router = useRouter();
  const pathname = usePathname();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);

  useEffect(() => {
    if (loading) return;
    if (!user) {
      router.replace("/login");
      return;
    }
    if (user.role !== allowedRole) {
      router.replace(getDashboardPath(user.role));
    }
  }, [user, loading, allowedRole, router]);

  if (loading || !user || user.role !== allowedRole) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-brand-bg">
        <div className="flex flex-col items-center gap-3">
          <div className="h-8 w-8 animate-spin rounded-full border-2 border-slate-300 border-t-charcoal" />
          <p className="text-sm font-medium text-slate-500">Checking your account...</p>
        </div>
      </div>
    );
  }

  const navItems = NAV_BY_ROLE[allowedRole];
  const meta = ROLE_META[allowedRole];
  const notifHref =
    allowedRole === "admin"
      ? "/admin/notifications"
      : allowedRole === "provider"
      ? "/provider/notifications"
      : "/customer/notifications";

  const handleLogout = async () => {
    await logout();
    router.replace("/");
  };

  return (
    <div className="flex min-h-screen bg-brand-bg text-navy">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-40 bg-navy/50 backdrop-blur-sm lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-50 flex w-64 flex-col bg-navy text-slate-200 transition-transform duration-200 lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-white/10 px-5">
          <BrandLogo href={getDashboardPath(allowedRole)} inverted size="md" />
          <button
            type="button"
            className="rounded-lg border border-white/15 px-2.5 py-1 text-xs font-semibold text-slate-300 hover:bg-white/10 hover:text-white lg:hidden"
            onClick={() => setSidebarOpen(false)}
          >
            Close
          </button>
        </div>

        <div className="px-5 py-3.5">
          <span
            className={`inline-flex items-center rounded-full border px-2.5 py-1 text-xs font-semibold ${meta.badge}`}
          >
            {meta.label}
          </span>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-2">
          {navItems.map((item) => {
            const active =
              pathname === item.href ||
              (item.href !== `/${allowedRole}/dashboard` && pathname.startsWith(item.href));
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setSidebarOpen(false)}
                className={`flex items-center justify-between rounded-lg px-3.5 py-2.5 text-sm font-medium transition ${
                  active
                    ? "bg-white/12 text-white shadow-sm"
                    : "text-slate-300 hover:bg-white/5 hover:text-white"
                }`}
              >
                <span>{item.label}</span>
                {item.label === "Notifications" && unreadCount > 0 && (
                  <span className="rounded-full bg-charcoal px-2 py-0.5 text-[11px] font-bold text-white">
                    {unreadCount > 99 ? "99+" : unreadCount}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-white/10 p-4">
          <div className="mb-3 rounded-lg bg-white/5 p-3">
            <p className="truncate text-sm font-semibold text-white">
              {user.provider_profile?.business_name || user.full_name}
            </p>
            <p className="truncate text-xs text-slate-400">{user.email}</p>
          </div>
          <button
            type="button"
            onClick={handleLogout}
            className="flex w-full items-center justify-center rounded-lg border border-white/15 px-3 py-2 text-xs font-semibold text-slate-200 transition hover:bg-white/10 hover:text-white"
          >
            Sign Out
          </button>
        </div>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/95 px-4 backdrop-blur sm:px-6 lg:px-8">
          <div className="flex min-w-0 items-center gap-3">
            <button
              type="button"
              onClick={() => setSidebarOpen(true)}
              className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-navy hover:bg-slate-50 lg:hidden"
            >
              Menu
            </button>
            <div className="min-w-0">
              <h1 className="truncate text-lg font-bold tracking-tight text-navy sm:text-xl">
                {pageTitle}
              </h1>
              {pageSubtitle && (
                <p className="hidden truncate text-xs text-slate-500 sm:block">
                  {pageSubtitle}
                </p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <span
              className={`hidden items-center rounded-full border px-2.5 py-1 text-xs font-medium sm:inline-flex ${
                connected
                  ? "border-[#CBD8C6] bg-[#EEF2EC] text-[#2F5238]"
                  : "border-slate-200 bg-slate-50 text-slate-500"
              }`}
            >
              {connected ? "Live" : "Connecting"}
            </span>

            {desktopPermission !== "unsupported" && (
              <button
                type="button"
                onClick={toggleDesktopNotifications}
                className={`hidden items-center rounded-lg border px-3 py-1.5 text-xs font-semibold transition md:inline-flex ${
                  desktopEnabled
                    ? "border-sand bg-sand-soft text-charcoal"
                    : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
              >
                {desktopEnabled ? "Alerts On" : "Desktop Alerts"}
              </button>
            )}

            <div className="relative">
              <button
                type="button"
                onClick={() => setNotifOpen((o) => !o)}
                className="relative inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-navy transition hover:bg-slate-50"
              >
                Alerts
                {unreadCount > 0 && (
                  <span className="flex h-5 min-w-[20px] items-center justify-center rounded-full bg-[#943A33] px-1 text-[10px] font-bold text-white">
                    {unreadCount > 99 ? "99+" : unreadCount}
                  </span>
                )}
              </button>

              {notifOpen && (
                <>
                  <div
                    className="fixed inset-0 z-40"
                    onClick={() => setNotifOpen(false)}
                  />
                  <div className="absolute right-0 z-50 mt-2 w-80 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-elevated sm:w-96">
                    <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3">
                      <span className="text-sm font-bold text-navy">
                        Notifications ({unreadCount} unread)
                      </span>
                      {unreadCount > 0 && (
                        <button
                          type="button"
                          onClick={markAllRead}
                          className="text-xs font-semibold text-taupe hover:underline"
                        >
                          Mark all read
                        </button>
                      )}
                    </div>
                    <div className="max-h-80 divide-y divide-slate-100 overflow-y-auto">
                      {notifications.length === 0 ? (
                        <p className="px-4 py-8 text-center text-sm text-slate-500">
                          No notifications yet.
                        </p>
                      ) : (
                        notifications.slice(0, 8).map((n) => (
                          <button
                            key={n.id}
                            type="button"
                            onClick={() => !n.is_read && markAsRead(n.id)}
                            className={`w-full px-4 py-3 text-left transition hover:bg-slate-50 ${
                              !n.is_read ? "bg-sand-soft/60" : "bg-white"
                            }`}
                          >
                            <div className="flex items-start justify-between gap-2">
                              <p className="text-xs font-bold text-navy">{n.title}</p>
                              {!n.is_read && (
                                <span className="rounded bg-charcoal px-1.5 py-0.5 text-[10px] font-bold text-white">
                                  New
                                </span>
                              )}
                            </div>
                            <p className="mt-0.5 line-clamp-2 text-xs text-slate-600">
                              {n.message}
                            </p>
                            <p className="mt-1 text-[11px] text-slate-400">
                              {formatDateTime(n.created_at)}
                            </p>
                          </button>
                        ))
                      )}
                    </div>
                    <div className="border-t border-slate-100 bg-slate-50 px-4 py-2.5 text-center">
                      <Link
                        href={notifHref}
                        onClick={() => setNotifOpen(false)}
                        className="text-xs font-semibold text-taupe hover:underline"
                      >
                        View all notifications
                      </Link>
                    </div>
                  </div>
                </>
              )}
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
