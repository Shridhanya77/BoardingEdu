/** Normalize labels consistently for canonical discovery and school URLs. */
export const DEFAULT_SCHOOL_DETAIL_URL_PATTERN = "/{slug}/{city}/{state}/{country}/";

let configuredSchoolDetailUrlPattern = DEFAULT_SCHOOL_DETAIL_URL_PATTERN;
let configuredCategoryProfilePatterns: Record<string, {
  pattern: string;
  categorySlug: string;
  seoTitle: string;
  metaDescription: string;
}> = {};

export function configureSchoolDetailUrlPattern(pattern?: string | null) {
  configuredSchoolDetailUrlPattern = pattern?.trim() || DEFAULT_SCHOOL_DETAIL_URL_PATTERN;
}

export function configureSchoolCategoryProfilePatterns(
  categories?: Array<{
    category_key?: string;
    profile_url_pattern?: string;
    listing_slug?: string;
    seo_title?: string;
    meta_description?: string;
  }> | null,
) {
  configuredCategoryProfilePatterns = {};
  for (const category of categories ?? []) {
    const key = category.category_key?.trim();
    const pattern = category.profile_url_pattern?.trim();
    if (key) {
      configuredCategoryProfilePatterns[key] = {
        pattern: pattern ?? "",
        categorySlug: toSeoSlug(category.listing_slug ?? ""),
        seoTitle: category.seo_title?.trim() ?? "",
        metaDescription: category.meta_description?.trim() ?? "",
      };
    }
  }
}

export function schoolCategorySeo(categoryKey?: string | null) {
  return categoryKey ? configuredCategoryProfilePatterns[categoryKey] : undefined;
}

function routeParamsForPattern(
  pattern: string,
  segments: string[],
  categorySlug?: string,
): Record<string, string> | null {
  const candidates = pattern.includes("/{locality}/")
    ? [pattern, pattern.replace("/{locality}/", "/")]
    : [pattern];
  for (const candidate of candidates) {
    const params = routeParamsForConcretePattern(candidate, segments, categorySlug);
    if (params) return params;
  }
  return null;
}

function routeParamsForConcretePattern(
  pattern: string,
  segments: string[],
  categorySlug?: string,
): Record<string, string> | null {
  const patternSegments = pattern.split("/").filter(Boolean);
  if (patternSegments.length !== segments.length) return null;
  const params: Record<string, string> = {};
  for (let index = 0; index < patternSegments.length; index += 1) {
    const token = /^\{([a-z][a-z0-9_]*)\}$/.exec(patternSegments[index] ?? "")?.[1];
    const value = toSeoSlug(segments[index] ?? "");
    if (!token) {
      if (toSeoSlug(patternSegments[index] ?? "") !== value) return null;
      continue;
    }
    if (token === "category" && categorySlug !== undefined && value !== categorySlug) return null;
    params[token] = value;
  }
  return params;
}

export type SchoolProfileRouteParams = Record<string, string> & {
  categoryKey: string;
  slug?: string;
  country?: string;
  state?: string;
  city?: string;
  locality?: string;
};

export function schoolCategoryProfileRouteParams(
  segments: string[],
): SchoolProfileRouteParams | null {
  for (const [categoryKey, category] of Object.entries(configuredCategoryProfilePatterns)) {
    if (!category.pattern) continue;
    const params = routeParamsForPattern(category.pattern, segments, category.categorySlug);
    if (params) return { ...params, categoryKey };
  }
  return null;
}

export function schoolProfileRouteParams(segments: string[]): SchoolProfileRouteParams | null {
  const categoryParams = schoolCategoryProfileRouteParams(segments);
  if (categoryParams) return categoryParams;
  const params = routeParamsForPattern(configuredSchoolDetailUrlPattern, segments);
  return params ? { ...params, categoryKey: "" } : null;
}

export function activeSchoolDetailUrlPattern(categoryKey?: string | null) {
  return (
    (categoryKey && configuredCategoryProfilePatterns[categoryKey]?.pattern)
    || configuredSchoolDetailUrlPattern
  );
}

export function toSeoSlug(value: string): string {
  return value
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .trim()
    .replace(/\?/g, "")
    .replace(/&/g, " and ")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}

export function withTrailingSlash(path: string): string {
  const url = new URL(path, "https://boardingeu.invalid");
  const lastSegment = url.pathname.slice(url.pathname.lastIndexOf("/") + 1);
  if (!url.pathname.endsWith("/") && !lastSegment.includes(".")) {
    url.pathname = `${url.pathname}/`;
  }
  return `${url.pathname}${url.search}${url.hash}`;
}

export function schoolSlugFromName(name: string): string {
  return toSeoSlug(name);
}

export function canonicalSchoolSlug(slug: string, schoolName = ""): string {
  const cleaned = toSeoSlug(slug);
  const uuidLike = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(slug.trim());
  if (!cleaned || uuidLike) return schoolSlugFromName(schoolName) || cleaned;
  return cleaned;
}

function inferredUrlCategory(
  primaryUrlCategory: string | undefined,
  schoolTypes: { type_code?: string; slug?: string; type_name?: string }[] | undefined,
) {
  if (primaryUrlCategory) return primaryUrlCategory;
  const codes = (schoolTypes ?? []).map((type) =>
    `${type.type_code ?? ""} ${type.slug ?? ""} ${type.type_name ?? ""}`.toLowerCase(),
  );
  if (codes.some((value) => value.includes("day-boarding") || value.includes("day boarding"))) {
    return "DAY_BOARDING_SCHOOLS";
  }
  if (codes.some((value) => value.includes("full-boarding") || value.includes("boarding-school"))) {
    return "BOARDING_SCHOOLS";
  }
  if (codes.some((value) => value.includes("day"))) return "DAY_SCHOOLS";
  return "";
}

export function schoolUrlCategoryKey(
  primaryUrlCategory?: string,
  schoolTypes?: { type_code?: string; slug?: string; type_name?: string }[],
) {
  return inferredUrlCategory(primaryUrlCategory, schoolTypes);
}

/**
 * Canonical school profile path: /{country}/{state}/{city}/{school}/.
 * Day and boarding schools share the same shape — the school type is never a
 * path segment, so each school has exactly one indexable URL.
 */
export function schoolProfilePathFromSlugs({
  countrySlug,
  stateSlug,
  citySlug,
  localitySlug,
  schoolSlug,
  schoolName,
  urlPattern,
  primaryUrlCategory,
  schoolTypes,
}: {
  countrySlug: string;
  stateSlug: string;
  citySlug: string;
  localitySlug?: string | null;
  schoolSlug: string;
  schoolName?: string;
  schoolTypes?: { type_code?: string; slug?: string; type_name?: string }[];
  schoolTypeName?: string | null;
  schoolTypeNames?: string[];
  primaryUrlCategory?: string;
  /** Override the active CMS `school_detail` pattern for this path. */
  urlPattern?: string;
}) {
  const categoryKey = inferredUrlCategory(primaryUrlCategory, schoolTypes);
  const categoryProfile = configuredCategoryProfilePatterns[categoryKey];
  let path = categoryProfile?.pattern || urlPattern?.trim() || configuredSchoolDetailUrlPattern;
  const replacements: Record<string, string> = {
    country: countrySlug,
    state: stateSlug,
    city: citySlug,
    locality: localitySlug ?? "",
    slug: canonicalSchoolSlug(schoolSlug, schoolName),
    category: categoryProfile?.categorySlug ?? "",
  };
  if (!localitySlug && path.includes("/{locality}/")) {
    path = path.replace("/{locality}/", "/");
  }
  for (const [token, raw] of Object.entries(replacements)) {
    path = path.split(`{${token}}`).join(toSeoSlug(raw));
  }
  if (!path.startsWith("/")) path = `/${path}`;
  return withTrailingSlash(path);
}

export type SchoolTypeCategory = "day-school" | "day-boarding-school" | "boarding-school";
export type HomeSchoolCategory = "day-school" | "residential-school";

export function homeSchoolCategoryFromValue(value?: string | null): HomeSchoolCategory | null {
  const normalized = value?.toLowerCase().replace(/_/g, "-");
  if (normalized === "day-school" || normalized === "day-schools") return "day-school";
  if (
    normalized === "boarding-school" ||
    normalized === "boarding-schools" ||
    normalized === "residential-school"
  ) return "residential-school";
  return null;
}

/**
 * Query value used by the `?home_category=` API filter. The backend accepts
 * `day-school` and `boarding-schools` (plus `residential-school`).
 */
export function homeSchoolCategoryPath(category: HomeSchoolCategory): "day-school" | "boarding-schools" {
  return category === "day-school" ? "day-school" : "boarding-schools";
}

/**
 * Final path segment of a typed listing URL, e.g. /india/karnataka/boarding_schools/.
 * Day Boarding belongs to both families, so only the two parent types get a segment.
 */
export function schoolCategorySegment(category: HomeSchoolCategory): "day_schools" | "boarding_schools" {
  return category === "day-school" ? "day_schools" : "boarding_schools";
}

export function homeSchoolCategories(typeCode: string, slug = "", name = ""): HomeSchoolCategory[] {
  const type = schoolTypeCategory(typeCode, slug, name);
  if (type === "day-boarding-school") return ["day-school", "residential-school"];
  if (type === "day-school") return ["day-school"];
  if (type === "boarding-school") return ["residential-school"];
  return [];
}

export function homeSchoolCategory(typeCode: string, slug = "", name = ""): HomeSchoolCategory | null {
  return homeSchoolCategories(typeCode, slug, name)[0] ?? null;
}

export function homeSchoolTypeIds(
  types: { school_type_id: string; type_code: string; slug: string; type_name: string }[],
  category: HomeSchoolCategory,
) {
  return types
    .filter((type) => homeSchoolCategories(type.type_code, type.slug, type.type_name).includes(category))
    .map((type) => type.school_type_id);
}

export function homeSchoolCategoryForIds(
  typeIds: string[],
  types: { school_type_id: string; type_code: string; slug: string; type_name: string }[],
): HomeSchoolCategory | null {
  const selectedTypes = typeIds
    .map((id) => types.find((item) => item.school_type_id === id))
    .filter((type): type is (typeof types)[number] => Boolean(type));
  if (!selectedTypes.length || selectedTypes.length !== typeIds.length) return null;

  const containsDayOnlyType = selectedTypes.some((type) =>
    schoolTypeCategory(type.type_code, type.slug, type.type_name) === "day-school",
  );
  const containsBoardingOnlyType = selectedTypes.some((type) =>
    schoolTypeCategory(type.type_code, type.slug, type.type_name) === "boarding-school",
  );
  if (containsDayOnlyType && !containsBoardingOnlyType) return "day-school";
  if (containsBoardingOnlyType) return "residential-school";
  return homeSchoolCategories(
    selectedTypes[0].type_code,
    selectedTypes[0].slug,
    selectedTypes[0].type_name,
  )[0] ?? null;
}

export function schoolTypeCategory(typeCode: string, slug = "", name = ""): SchoolTypeCategory | null {
  const value = `${typeCode} ${slug} ${name}`.toLowerCase().replace(/_/g, "-");
  if (/day[- ]boarding|day\s*cum|day-cum|daycum/.test(value)) return "day-boarding-school";
  if (/^(boarding|residential)(\s|$)|\bboarding-school\b|\bresidential-school\b/.test(value)) return "boarding-school";
  if (/full[- ]boarding/.test(value)) return "boarding-school";
  if (/\bday\b|day-school/.test(value)) return "day-school";
  return null;
}

export function schoolTypeLabel(typeCode: string, slug = "", name = "") {
  const category = schoolTypeCategory(typeCode, slug, name);
  return category === "day-school" ? "Day School"
    : category === "boarding-school" ? "Boarding School"
      : category === "day-boarding-school" ? "Day Boarding School" : name;
}

export const schoolTypePath = (typeCode: string, slug = "", name = "") =>
  schoolTypeCategory(typeCode, slug, name) === "day-school" ? "day-school" : "residential-school";

export function isDiscoverableSchoolType(typeCode: string, slug = "", name = "") {
  return schoolTypeCategory(typeCode, slug, name) !== null;
}
