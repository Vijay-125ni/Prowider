import { NotificationListView } from "@/components/NotificationListView";
import { PortalShell } from "@/components/PortalShell";

export default function CustomerNotificationsPage() {
  return (
    <PortalShell
      allowedRole="customer"
      pageTitle="Notifications"
    >
      <NotificationListView />
    </PortalShell>
  );
}
