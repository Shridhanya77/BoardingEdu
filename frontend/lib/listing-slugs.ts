import type { WebsiteConfiguration } from "@/lib/api";
import { toSeoSlug, type HomeSchoolCategory } from "@/lib/seo-slugs";

/** Built-in slugs (always accepted; redirect to admin slug when different). */
export const LEGACY_DAY_SLUGS = ["day-school", "day-schools"];
export const LEGACY_BOARDING_SLUGS = [
  "boarding-school",
  "boarding-schools",
  "residential-school",
  "residential-schools",
];
export const LEGACY_DAY_BOARDING_SLUGS = ["day-boarding-school", "day-boarding-schools"];

export type ListingSlugConfig = {
  day: string;
  boarding: string;
  dayBoarding: string;
};

export const DEFAULT_LISTING_SLUG_CONFIG: ListingSlugConfig = {
  day: "day-schools",
  boarding: "boarding-schools",
  dayBoarding: "day-boarding-schools",
};

const CATEGORY_KEYS = {
  day: "DAY_SCHOOLS",
  boarding: "BOARDING_SCHOOLS",
  dayBoarding: "DAY_BOARDING_SCHOOLS",
} as const;

function slugForCategoryKey(
  config: WebsiteConfiguration | null,
  categoryKey: string,
  fallback: string,
): string {
  const row = config?.categories?.find((item) => item.category_key === categoryKey);
  const custom = row?.listing_slug?.trim();
  return custom ? toSeoSlug(custom) : fallback;
}

export function listingSlugConfigFromWebsite(
  config: WebsiteConfiguration | null,
): ListingSlugConfig {
  return {
    day: slugForCategoryKey(config, CATEGORY_KEYS.day, DEFAULT_LISTING_SLUG_CONFIG.day),
    boarding: slugForCategoryKey(config, CATEGORY_KEYS.boarding, DEFAULT_LISTING_SLUG_CONFIG.boarding),
    dayBoarding: slugForCategoryKey(config, CATEGORY_KEYS.dayBoarding, DEFAULT_LISTING_SLUG_CONFIG.dayBoarding),
  };
}

export type PlaceListingCategory = HomeSchoolCategory | "day-boarding-school";

export function canonicalListingSlug(
  category: PlaceListingCategory | null | undefined,
  slugs: ListingSlugConfig = DEFAULT_LISTING_SLUG_CONFIG,
): string | null {
  if (!category) return null;
  if (category === "day-boarding-school") return slugs.dayBoarding;
  return category === "day-school" ? slugs.day : slugs.boarding;
}

/** Resolve trailing path segment to listing category (custom + legacy slugs). */
export function homeSchoolCategoryFromListingSlug(
  value: string | null | undefined,
  slugs: ListingSlugConfig = DEFAULT_LISTING_SLUG_CONFIG,
): PlaceListingCategory | null {
  const normalized = toSeoSlug(value || "");
  if (!normalized) return null;

  if (normalized === toSeoSlug(slugs.dayBoarding) || LEGACY_DAY_BOARDING_SLUGS.includes(normalized)) {
    return "day-boarding-school";
  }
  if (normalized === toSeoSlug(slugs.day) || LEGACY_DAY_SLUGS.includes(normalized)) {
    return "day-school";
  }
  if (normalized === toSeoSlug(slugs.boarding) || LEGACY_BOARDING_SLUGS.includes(normalized)) {
    return "residential-school";
  }
  return null;
}

/** True when the path segment is a typed listing slug (admin or legacy). */
export function isListingCategorySegment(
  segment: string | null | undefined,
  slugs: ListingSlugConfig = DEFAULT_LISTING_SLUG_CONFIG,
): boolean {
  return homeSchoolCategoryFromListingSlug(segment, slugs) !== null;
}

/** If the URL uses a legacy slug, return the canonical path (with trailing slash). */
export function canonicalTypedListingRedirect(
  segments: string[],
  slugs: ListingSlugConfig,
): string | null {
  if (!segments.length) return null;
  const last = segments[segments.length - 1] ?? "";
  const category = homeSchoolCategoryFromListingSlug(last, slugs);
  if (!category) return null;
  const canonicalLast = canonicalListingSlug(category, slugs);
  if (!canonicalLast || toSeoSlug(last) === toSeoSlug(canonicalLast)) return null;
  const next = [...segments.slice(0, -1), canonicalLast];
  return `/${next.join("/")}/`;
}