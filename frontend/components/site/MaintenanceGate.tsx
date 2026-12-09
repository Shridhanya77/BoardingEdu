"use client";

import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useWebsiteConfig } from "@/lib/website-config";

export default function MaintenanceGate({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const config = useWebsiteConfig();
  const maintenance = config?.settings.maintenance_mode === true;
  const allowed = pathname.startsWith("/dashboard") || pathname.startsWith("/login");
  if (!maintenance || allowed) return <>{children}</>;

  const message = typeof config?.settings.maintenance_message === "string" && config.settings.maintenance_message
    ? config.settings.maintenance_message
    : "BoardingEdu is temporarily unavailable while we update the site. Please check back shortly.";
  const name = typeof config?.settings.website_name === "string" && config.settings.website_name
    ? config.settings.website_name
    : "BoardingEdu";

  return (
    <main className="info-page">
      <section className="info-page__hero">
        <span className="info-page__eyebrow">{name}</span>
        <h1>We&apos;ll be back soon</h1>
        <p>{message}</p>
      </section>
    </main>
  );
}
