import { PortalShell } from "@/components/PortalShell";
import { ProfileView } from "@/components/ProfileView";

export default function ProviderProfilePage() {
  return (
    <PortalShell
      allowedRole="provider"
      pageTitle="Business Profile"
      pageSubtitle="Update your business name, city, contact details, and description."
    >
      <ProfileView />
    </PortalShell>
  );
}
