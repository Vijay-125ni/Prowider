import { PortalShell } from "@/components/PortalShell";
import { ProfileView } from "@/components/ProfileView";

export default function CustomerProfilePage() {
  return (
    <PortalShell
      allowedRole="customer"
      pageTitle="My Profile"
      pageSubtitle="Manage your personal contact details."
    >
      <ProfileView />
    </PortalShell>
  );
}
