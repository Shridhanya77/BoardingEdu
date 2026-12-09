import { loadPublicWebsiteConfig } from "@/lib/cms-metadata";
import { canonicalSchoolSlug, toSeoSlug, withTrailingSlash } from "@/lib/seo-slugs";
import type { WebsiteConfiguration } from "@/lib/api";

const DEFAULT_SCHOOL_DETAIL = "/{country}/{state}/{city}/{slug}/";

export function schoolDetailPatternFromConfig(config: WebsiteConfiguration | null): string {
  const rows = config?.url_templates as Array<{ key?: string; pattern?: string }> | undefined;
  const match = rows?.find((row) => row.key === "school_detail");
  const pattern = match?.pattern?.trim();
  return pattern || DEFAULT_SCHOOL_DETAIL;
}

export function pathFromUrlTemplate(
  pattern: string,
  values: Record<string, string>,
): string {
  let path = pattern;
  for (const [token, raw] of Object.entries(values)) {
    path = path.split(`{${token}}`).join(toSeoSlug(raw));
  }
  if (!path.startsWith("/")) path = `/${path}`;
  return withTrailingSlash(path);
}

export function schoolProfilePathFromTemplate(
  pattern: string,
  slugs: {
    countrySlug: string;
    stateSlug: string;
    citySlug: string;
    schoolSlug: string;
    schoolName?: string;
  },
): string {
  return pathFromUrlTemplate(pattern, {
    country: slugs.countrySlug,
    state: slugs.stateSlug,
    city: slugs.citySlug,
    slug: canonicalSchoolSlug(slugs.schoolSlug, slugs.schoolName ?? ""),
  });
}

let cachedPattern: string | null = null;

export async function activeSchoolDetailPattern(): Promise<string> {
  if (cachedPattern) return cachedPattern;
  const config = await loadPublicWebsiteConfig();
  cachedPattern = schoolDetailPatternFromConfig(config);
  return cachedPattern;
}

export async function schoolProfilePathFromCmsTemplate(slugs: {
  countrySlug: string;
  stateSlug: string;
  citySlug: string;
  schoolSlug: string;
  schoolName?: string;
}) {
  const pattern = await activeSchoolDetailPattern();
  return schoolProfilePathFromTemplate(pattern, slugs);
}