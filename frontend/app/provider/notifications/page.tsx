import { NotificationListView } from "@/components/NotificationListView";
import { PortalShell } from "@/components/PortalShell";

export default function ProviderNotificationsPage() {
  return (
    <PortalShell
      allowedRole="provider"
      pageTitle="Notifications"
      pageSubtitle="Instant alerts for lead assignments, quotas, and subscription updates."
    >
      <NotificationListView />
    </PortalShell>
  );
}
