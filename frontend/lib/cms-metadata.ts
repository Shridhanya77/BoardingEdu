import type { Metadata } from "next";
import { website, type WebsiteConfiguration } from "@/lib/api";
import { SITE_NAME, SITE_URL } from "@/lib/site";
import {
  configureSchoolCategoryProfilePatterns,
  configureSchoolDetailUrlPattern,
  withTrailingSlash,
} from "@/lib/seo-slugs";

const DEFAULT_TITLE = "Find the Right School for Your Child | BoardingEdu";
const DEFAULT_DESCRIPTION =
  "Explore day, day boarding, and boarding schools in India. Compare locations, boards, fees, and facilities, then contact schools directly.";

let cachedConfig: WebsiteConfiguration | null = null;
let cachedAt = 0;
let pendingConfig: Promise<WebsiteConfiguration | null> | null = null;
const CONFIG_CACHE_TTL_MS = 15_000;

const STATIC_TEMPLATE_KEYS: Record<string, string> = {
  "/": "homepage",
  "/schools/": "school_directory",
  "/schools/boarding-schools/": "boarding_listing",
  "/schools/day-schools/": "day_listing",
  "/blogs/": "blog_listing",
  "/about/": "about",
  "/contact/": "contact",
  "/counselling/": "counselling",
  "/compare/": "compare",
  "/reviews/": "reviews",
  "/fee-calculator/": "fee_calculator",
  "/colleges/engineering/": "engineering_listing",
  "/colleges/management/": "management_listing",
  "/guides/": "guides",
  "/grievance/": "grievance",
  "/cookies/": "cookies",
};

function configuredTemplatePath(config: WebsiteConfiguration | null, path: string) {
  const key = STATIC_TEMPLATE_KEYS[path];
  if (!key) return path;
  const pattern = config?.url_templates.find((item) => item.key === key)?.pattern;
  if (!pattern) return path;
  if (key === "boarding_listing" || key === "day_listing") {
    const categoryKey = key === "boarding_listing" ? "BOARDING_SCHOOLS" : "DAY_SCHOOLS";
    const slug = config?.categories.find((category) => category.category_key === categoryKey)?.listing_slug;
    return slug ? pattern.split("{listing_slug}").join(slug) : pattern;
  }
  if (key === "engineering_listing" || key === "management_listing") {
    const category = key === "engineering_listing" ? "engineering" : "management";
    return pattern.split("{category}").join(category);
  }
  return pattern;
}

export async function loadPublicWebsiteConfig(): Promise<WebsiteConfiguration | null> {
  if (cachedConfig && Date.now() - cachedAt < CONFIG_CACHE_TTL_MS) return cachedConfig;
  if (!pendingConfig) {
    pendingConfig = website.publicConfig().then((config) => {
      cachedConfig = config;
      cachedAt = Date.now();
      configureSchoolDetailUrlPattern(
        config.url_templates.find((item) => item.key === "school_detail")?.pattern,
      );
      configureSchoolCategoryProfilePatterns(config.categories);
      return config;
    }).catch((reason: unknown) => {
      console.error("Could not load public website configuration.", reason);
      return null;
    }).finally(() => {
      pendingConfig = null;
    });
  }
  return pendingConfig;
}

export type SchoolListingSEO = {
  path: string;
  listing_category: "DAY_SCHOOLS" | "BOARDING_SCHOOLS" | "DAY_BOARDING_SCHOOLS";
  listing_board?: string | null;
  listing_gender?: "COED" | "BOYS" | "GIRLS";
  listing_academic_year_code?: string;
  listing_ordering?: "-review_count" | "-average_rating" | "-is_featured" | "annual_fee" | "-annual_fee" | "";
};

function isSchoolListingSEO(value: Record<string, unknown>): value is Record<string, unknown> & SchoolListingSEO {
  return (
    typeof value.path === "string" &&
    ["DAY_SCHOOLS", "BOARDING_SCHOOLS", "DAY_BOARDING_SCHOOLS"].includes(
      String(value.listing_category),
    )
  );
}

export function schoolListingSEOForPath(
  config: WebsiteConfiguration | null,
  path: string,
): SchoolListingSEO | null {
  const normalizedPath = withTrailingSlash(path.startsWith("/") ? path : `/${path}`);
  const listing = config?.seo.items.find(
    (item) =>
      isSchoolListingSEO(item) &&
      withTrailingSlash(item.path.startsWith("/") ? item.path : `/${item.path}`) === normalizedPath,
  );
  return listing && isSchoolListingSEO(listing) ? listing : null;
}

function textSetting(value: unknown) {
  return typeof value === "string" ? value.trim() : "";
}

function record(value: unknown) {
  return value && typeof value === "object" ? value as Record<string, unknown> : {};
}

export function metadataFromWebsiteConfig(config: WebsiteConfiguration | null): Metadata {
  const homepagePath = configuredTemplatePath(config, "/");
  const seo = config?.seo.items.find((item) => item.path === homepagePath || item.path === "/") ?? {};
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
  const canonical = textSetting(seo.canonical_url) || homepagePath;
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
  const canonicalPath = configuredTemplatePath(config, normalized);
  const seo = config?.seo.items.find(
    (item) => item.path === canonicalPath || item.path === normalized,
  ) ?? {};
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
  const canonical = textSetting((seo as { canonical_url?: string }).canonical_url) || canonicalPath;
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
