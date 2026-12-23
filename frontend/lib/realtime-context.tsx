"use client";

import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from "react";
import { API_BASE_URL, apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { NotificationItem } from "@/lib/types";

export interface RealtimeEventPayload {
  id: string;
  type: string;
  timestamp: string;
  data: Record<string, any>;
}

interface RealtimeContextValue {
  connected: boolean;
  notifications: NotificationItem[];
  unreadCount: number;
  lastEvent: RealtimeEventPayload | null;
  desktopEnabled: boolean;
  desktopPermission: NotificationPermission | "unsupported";
  refreshNotifications: () => Promise<void>;
  markAsRead: (id: string) => Promise<void>;
  markAllRead: () => Promise<void>;
  toggleDesktopNotifications: () => Promise<void>;
}

const RealtimeContext = createContext<RealtimeContextValue | undefined>(undefined);
const DESKTOP_PREF_KEY = "prowider_desktop_notifications_enabled";

export function RealtimeProvider({ children }: { children: React.ReactNode }) {
  const { user } = useAuth();
  const [connected, setConnected] = useState(false);
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [lastEvent, setLastEvent] = useState<RealtimeEventPayload | null>(null);
  const [desktopEnabled, setDesktopEnabled] = useState(false);
  const [desktopPermission, setDesktopPermission] = useState<NotificationPermission | "unsupported">("default");
  const seenEventIdsRef = useRef<Set<string>>(new Set());

  useEffect(() => {
    if (typeof window === "undefined") return;
    if (!("Notification" in window)) {
      setDesktopPermission("unsupported");
      return;
    }
    setDesktopPermission(Notification.permission);
    const saved = window.localStorage.getItem(DESKTOP_PREF_KEY);
    setDesktopEnabled(saved === "true" && Notification.permission === "granted");
  }, []);

  const refreshNotifications = useCallback(async () => {
    if (!user) {
      setNotifications([]);
      setUnreadCount(0);
      return;
    }
    try {
      const res = await apiFetch<{
        notifications: NotificationItem[];
        unread_count: number;
      }>("/api/notifications?page=1&page_size=20");
      setNotifications(res.notifications || []);
      setUnreadCount(res.unread_count || 0);
    } catch {
      // ignore if session transitioning
    }
  }, [user]);

  useEffect(() => {
    refreshNotifications();
  }, [refreshNotifications]);

  const showDesktopNotification = useCallback(
    (title: string, body: string) => {
      if (typeof window === "undefined" || !("Notification" in window)) return;
      if (!desktopEnabled || Notification.permission !== "granted") return;
      // Show desktop notifications when tab is backgrounded or user enabled them
      if (document.hidden || document.visibilityState === "hidden") {
        try {
          new Notification(title, {
            body,
            tag: `prowider-${Date.now()}`,
          });
        } catch {
          // ignore browser-specific Notification constructor limits
        }
      }
    },
    [desktopEnabled]
  );

  const toggleDesktopNotifications = useCallback(async () => {
    if (typeof window === "undefined" || !("Notification" in window)) {
      setDesktopPermission("unsupported");
      return;
    }
    if (desktopEnabled) {
      window.localStorage.setItem(DESKTOP_PREF_KEY, "false");
      setDesktopEnabled(false);
      return;
    }
    let perm = Notification.permission;
    if (perm === "default") {
      perm = await Notification.requestPermission();
    }
    setDesktopPermission(perm);
    if (perm === "granted") {
      window.localStorage.setItem(DESKTOP_PREF_KEY, "true");
      setDesktopEnabled(true);
      try {
        new Notification("Prowider Notifications Enabled", {
          body: "You will receive real-time alerts for new leads and platform updates.",
        });
      } catch {
        // ignore
      }
    } else {
      window.localStorage.setItem(DESKTOP_PREF_KEY, "false");
      setDesktopEnabled(false);
    }
  }, [desktopEnabled]);

  useEffect(() => {
    if (!user) {
      setConnected(false);
      return;
    }

    const eventTypes = [
      "lead_assigned",
      "lead_allocation_pending",
      "quota_updated",
      "subscription_activated",
      "notification_created",
      "notification_updated",
    ];

    const es = new EventSource(`${API_BASE_URL}/api/events/stream`, {
      withCredentials: true,
    });

    const handleEvent = (raw: MessageEvent) => {
      try {
        const parsed = JSON.parse(raw.data) as RealtimeEventPayload;
        if (parsed.id && seenEventIdsRef.current.has(parsed.id)) {
          return; // deduplicate replayed events
        }
        if (parsed.id) {
          seenEventIdsRef.current.add(parsed.id);
          if (seenEventIdsRef.current.size > 300) {
            const first = seenEventIdsRef.current.values().next().value;
            if (first) seenEventIdsRef.current.delete(first);
          }
        }
        setLastEvent(parsed);

        if (parsed.type === "notification_created") {
          refreshNotifications();
          showDesktopNotification(
            String(parsed.data?.title || "Prowider Alert"),
            String(parsed.data?.message || "You have a new update.")
          );
        } else if (parsed.type === "notification_updated") {
          refreshNotifications();
        } else if (parsed.type === "lead_assigned") {
          showDesktopNotification(
            "New Lead Update",
            `Reference ${parsed.data?.reference_code || ""} has been assigned.`
          );
        }
      } catch {
        // ignore malformed frame
      }
    };

    es.onopen = () => setConnected(true);
    es.onerror = () => setConnected(false);
    es.addEventListener("connected", () => setConnected(true));
    for (const t of eventTypes) {
      es.addEventListener(t, handleEvent);
    }

    return () => {
      es.close();
      setConnected(false);
    };
  }, [user, refreshNotifications, showDesktopNotification]);

  const markAsRead = useCallback(async (id: string) => {
    try {
      const res = await apiFetch<{ unread_count: number }>(
        `/api/notifications/${id}/read`,
        { method: "PATCH" }
      );
      setNotifications((prev) =>
        prev.map((n) => (n.id === id ? { ...n, is_read: true } : n))
      );
      setUnreadCount(res.unread_count);
    } catch {
      // ignore
    }
  }, []);

  const markAllRead = useCallback(async () => {
    try {
      await apiFetch("/api/notifications/read-all", { method: "PATCH" });
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
      setUnreadCount(0);
    } catch {
      // ignore
    }
  }, []);

  return (
    <RealtimeContext.Provider
      value={{
        connected,
        notifications,
        unreadCount,
        lastEvent,
        desktopEnabled,
        desktopPermission,
        refreshNotifications,
        markAsRead,
        markAllRead,
        toggleDesktopNotifications,
      }}
    >
      {children}
    </RealtimeContext.Provider>
  );
}

export function useRealtime() {
  const ctx = useContext(RealtimeContext);
  if (!ctx) throw new Error("useRealtime must be used inside RealtimeProvider");
  return ctx;
}
