import { Suspense } from "react";
import { AdminShell, RequireAuth } from "@/components/shell";
import { Spinner } from "@/components/ui";

export default function AdminLayout({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<Spinner />}>
      <RequireAuth staffOnly>
        <AdminShell>{children}</AdminShell>
      </RequireAuth>
    </Suspense>
  );
}
