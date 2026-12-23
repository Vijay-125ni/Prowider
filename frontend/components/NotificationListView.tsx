"use client";

import React from "react";
import { StatusBadge } from "@/components/StatusBadge";
import { useRealtime } from "@/lib/realtime-context";
import { formatDateTime } from "@/lib/types";

export function NotificationListView() {
  const {
    notifications,
    unreadCount,
    markAsRead,
    markAllRead,
    desktopEnabled,
    desktopPermission,
    toggleDesktopNotifications,
  } = useRealtime();

  return (
    <div className="space-y-6">
      <div className="pw-card flex flex-col gap-4 p-5 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h2 className="text-base font-bold text-navy">Notifications</h2>
          <p className="text-sm text-slate-500">
            {unreadCount} unread message{unreadCount === 1 ? "" : "s"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {desktopPermission !== "unsupported" && (
            <button
              type="button"
              onClick={toggleDesktopNotifications}
              className="pw-btn-secondary"
            >
              {desktopEnabled ? "Turn Off Desktop Alerts" : "Turn On Desktop Alerts"}
            </button>
          )}
          <button
            type="button"
            disabled={unreadCount === 0}
            onClick={markAllRead}
            className="pw-btn-primary"
          >
            Mark All Read
          </button>
        </div>
      </div>

      <div className="pw-card overflow-hidden">
        {notifications.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <p className="text-sm font-semibold text-navy">No notifications yet</p>
            <p className="mt-1 text-xs text-slate-500">
              Updates about your requests, new leads, and account will appear here.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-slate-100">
            {notifications.map((n) => (
              <div
                key={n.id}
                className={`flex flex-col gap-3 p-5 sm:flex-row sm:items-start sm:justify-between ${
                  !n.is_read ? "bg-sand-soft/60" : "bg-white"
                }`}
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    {!n.is_read && (
                      <span className="rounded bg-charcoal px-1.5 py-0.5 text-[10px] font-bold text-white">
                        New
                      </span>
                    )}
                    <h3 className="text-sm font-bold text-navy">{n.title}</h3>
                    <StatusBadge status={n.category} />
                    {n.enquiry_reference && (
                      <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                        {n.enquiry_reference}
                      </span>
                    )}
                  </div>
                  <p className="text-sm text-slate-600">{n.message}</p>
                  <p className="text-xs text-slate-400">{formatDateTime(n.created_at)}</p>
                </div>
                {!n.is_read && (
                  <button
                    type="button"
                    onClick={() => markAsRead(n.id)}
                    className="pw-btn-secondary shrink-0 py-1.5 text-xs"
                  >
                    Mark Read
                  </button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
