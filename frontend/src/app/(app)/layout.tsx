import { Suspense } from "react";
import { AppLayoutClient } from "@/components/app-layout-client";
import { Spinner } from "@/components/ui";

// The signed-in app is rendered in the browser (it depends on the session and the URL),
// so it streams in behind a Suspense boundary.
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <Suspense fallback={<Spinner />}>
      <AppLayoutClient>{children}</AppLayoutClient>
    </Suspense>
  );
}
