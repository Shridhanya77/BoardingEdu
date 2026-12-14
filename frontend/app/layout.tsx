import type { Metadata, Viewport } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import NavBar from "@/components/NavBar";
import CategoryContactStrip from "@/components/site/CategoryContactStrip";
import JsonLd from "@/components/JsonLd";
import { AuthProvider } from "@/lib/auth";
import { SearchExperienceProvider } from "@/lib/search-experience";
import SearchAnalyticsConsent from "@/components/SearchAnalyticsConsent";
import PublicSiteFooter from "@/components/home/PublicSiteFooter";
import MobileTabBar from "@/components/home/MobileTabBar";
import GlobalSearchPalette from "@/components/search/GlobalSearchPalette";
import { ToastProvider } from "@/components/ui/Toast";
import { organizationJsonLd, websiteJsonLd } from "@/lib/structured-data";
import { loadPublicWebsiteConfig, metadataFromWebsiteConfig } from "@/lib/cms-metadata";
import MaintenanceGate from "@/components/site/MaintenanceGate";
import CmsFocusHighlighter from "@/components/site/CmsFocusHighlighter";
import { ListingSlugProvider } from "@/lib/listing-slug-context";
import { SchoolPageContactProvider } from "@/components/site/SchoolPageContactContext";
import { Suspense } from "react";

const inter = Inter({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-inter",
});

const googleSiteVerification = process.env.NEXT_PUBLIC_GOOGLE_SITE_VERIFICATION;

export const viewport: Viewport = {
  themeColor: "#0f3d2e",
  colorScheme: "light",
  width: "device-width",
  initialScale: 1,
};

export async function generateMetadata(): Promise<Metadata> {
  const config = await loadPublicWebsiteConfig();
  const siteName = typeof config?.settings.website_name === "string" && config.settings.website_name
    ? config.settings.website_name
    : "BoardingEdu";
  return {
    ...metadataFromWebsiteConfig(config),
    manifest: "/manifest.webmanifest",
    appleWebApp: {
      capable: true,
      title: siteName,
      statusBarStyle: "default",
    },
    formatDetection: { telephone: false, address: false, email: false },
    ...(googleSiteVerification
      ? { verification: { google: googleSiteVerification } }
      : {}),
  };
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={inter.variable}>
      <body>
        {/*
          AuthProvider wraps the whole site because:
          1. NavBar reads useAuth() to show Login/Signup vs. user menu.
          2. /login, /signup, and school detail pages all use useAuth().
        */}
        <AuthProvider>
          <SearchExperienceProvider>
            <ListingSlugProvider>
              <SchoolPageContactProvider>
                <ToastProvider>
                  <JsonLd data={organizationJsonLd()} />
                  <JsonLd data={websiteJsonLd()} />
                  <NavBar />
                  <Suspense fallback={null}>
                    <CmsFocusHighlighter />
                  </Suspense>
                  <CategoryContactStrip />
                  <GlobalSearchPalette />
                  <MaintenanceGate>{children}</MaintenanceGate>
                  <SearchAnalyticsConsent />
                  <PublicSiteFooter />
                  <MobileTabBar />
                </ToastProvider>
              </SchoolPageContactProvider>
            </ListingSlugProvider>
          </SearchExperienceProvider>
        </AuthProvider>
      </body>
    </html>
  );
}
