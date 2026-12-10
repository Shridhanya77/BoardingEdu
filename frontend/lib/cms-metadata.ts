import type { Metadata } from "next";
import { website, type WebsiteConfiguration } from "@/lib/api";
import { SITE_NAME, SITE_URL } from "@/lib/site";
import { configureSchoolDetailUrlPattern } from "@/lib/seo-slugs";

const DEFAULT_TITLE = "Find the Right School for Your Child | BoardingEdu";
const DEFAULT_DESCRIPTION =
  "Explore day, day boarding, and boarding schools in India. Compare locations, boards, fees, and facilities, then contact schools directly.";

export async function loadPublicWebsiteConfig(): Promise<WebsiteConfiguration | null> {
  try {
    const config = await website.publicConfig();
    configureSchoolDetailUrlPattern(
      config.url_templates.find((item) => item.key === "school_detail")?.pattern,
    );
    return config;
  } catch (reason) {
    console.error("Could not load public website configuration.", reason);
    return null;
  }
}

function textSetting(value: unknown) {
  return typeof value === "string" ? value.trim() : "";
}

function record(value: unknown) {
  return value && typeof value === "object" ? value as Record<string, unknown> : {};
}

export function metadataFromWebsiteConfig(config: WebsiteConfiguration | null): Metadata {
  const seo = config?.seo.items.find((item) => item.path === "/") ?? {};
  const openGraph = record(seo.open_graph);
  const twitter = record(seo.twitter_card);
  const branding = config?.branding ?? {};
  const settings = config?.settings ?? {};
  const siteName = textSetting(settings.website_name) || textSetting(branding.brand_name) || SITE_NAME;
  const title = textSetting(seo.title) || DEFAULT_TITLE;
  const description = textSetting(seo.description) || textSetting(settings.description) || DEFAULT_DESCRIPTION;
  const favicon = textSetting(branding.favicon) || "/BoardingEdu_LOGO.jpeg";
  const appleIcon = textSetting(branding.apple_touch_icon) || favicon;
  const shareImage = textSetting(branding.social_sharing_image)
    || textSetting(branding.open_graph_image)
    || textSetting(openGraph.image)
    || `${SITE_URL}/BoardingEdu_LOGO.jpeg`;
  const canonical = textSetting(seo.canonical_url) || "/";
  const robots = textSetting(seo.robots) || "index,follow";
  const index = !robots.includes("noindex");
  const follow = !robots.includes("nofollow");

  return {
    metadataBase: new URL(SITE_URL),
    title,
    description,
    applicationName: siteName,
    authors: [{ name: siteName, url: SITE_URL }],
    creator: siteName,
    publisher: siteName,
    icons: {
      icon: [{ url: favicon }],
      shortcut: [{ url: favicon }],
      apple: [{ url: appleIcon }],
    },
    alternates: { canonical },
    robots: { index, follow },
    openGraph: {
      type: "website",
      siteName,
      locale: "en_IN",
      title: textSetting(openGraph.title) || title,
      description: textSetting(openGraph.description) || description,
      url: textSetting(openGraph.url) || SITE_URL,
      images: [{ url: shareImage }],
    },
    twitter: {
      card: textSetting(twitter.card) === "summary" ? "summary" : "summary_large_image",
      title: textSetting(twitter.title) || title,
      description: textSetting(twitter.description) || description,
      images: [textSetting(twitter.image) || shareImage],
    },
  };
}

/** SEO for a public path from CMS `SEOSettings` + site defaults. */
export function metadataFromWebsiteConfigForPath(
  config: WebsiteConfiguration | null,
  path: string,
  fallbacks?: { title?: string; description?: string; keywords?: string[] },
): Metadata {
  const normalized = path.startsWith("/") ? path : `/${path}`;
  const seo = config?.seo.items.find((item) => item.path === normalized) ?? {};
  const openGraph = record((seo as { open_graph?: unknown }).open_graph ?? seo.open_graph);
  const twitter = record((seo as { twitter_card?: unknown }).twitter_card ?? seo.twitter_card);
  const branding = config?.branding ?? {};
  const settings = config?.settings ?? {};
  const siteName = textSetting(settings.website_name) || textSetting(branding.brand_name) || SITE_NAME;
  const title =
    textSetting((seo as { title?: string }).title)
    || textSetting((seo as { seo_title?: string }).seo_title)
    || fallbacks?.title
    || siteName;
  const description =
    textSetting((seo as { description?: string }).description)
    || textSetting((seo as { seo_description?: string }).seo_description)
    || fallbacks?.description
    || textSetting(settings.description)
    || DEFAULT_DESCRIPTION;
  const favicon = textSetting(branding.favicon) || "/BoardingEdu_LOGO.jpeg";
  const appleIcon = textSetting(branding.apple_touch_icon) || favicon;
  const shareImage =
    textSetting(branding.social_sharing_image)
    || textSetting(openGraph.image)
    || `${SITE_URL}/BoardingEdu_LOGO.jpeg`;
  const canonical = textSetting((seo as { canonical_url?: string }).canonical_url) || normalized;
  const robots = textSetting((seo as { robots?: string }).robots) || "index,follow";
  const index = !robots.includes("noindex");
  const follow = !robots.includes("nofollow");

  return {
    metadataBase: new URL(SITE_URL),
    title,
    description,
    keywords: fallbacks?.keywords,
    applicationName: siteName,
    alternates: { canonical },
    robots: { index, follow },
    icons: {
      icon: [{ url: favicon }],
      shortcut: [{ url: favicon }],
      apple: [{ url: appleIcon }],
    },
    openGraph: {
      type: "website",
      siteName,
      locale: "en_IN",
      title: textSetting(openGraph.title) || title,
      description: textSetting(openGraph.description) || description,
      url: `${SITE_URL}${canonical}`,
      images: [{ url: shareImage }],
    },
    twitter: {
      card: "summary_large_image",
      title: textSetting(twitter.title) || title,
      description: textSetting(twitter.description) || description,
      images: [textSetting(twitter.image) || shareImage],
    },
  };
}

export async function cmsMetadataForPath(
  path: string,
  fallbacks?: { title?: string; description?: string; keywords?: string[] },
): Promise<Metadata> {
  const config = await loadPublicWebsiteConfig();
  return metadataFromWebsiteConfigForPath(config, path, fallbacks);
}
