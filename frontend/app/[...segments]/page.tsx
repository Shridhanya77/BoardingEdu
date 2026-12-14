import type { Metadata } from "next";
import { notFound, redirect } from "next/navigation";
import { ApiError, fetchAllPages, geography, schools, website } from "@/lib/api";
import type { BoardListItem, CityListItem, CountryListItem, LocationListItem, SchoolDetail, SchoolTypeListItem, StateListItem } from "@/lib/api";
import {
  homeSchoolCategoryFromValue,
  homeSchoolTypeIds,
  schoolTypeCategory,
  schoolTypeLabel,
  schoolProfilePathFromSlugs,
  schoolCategorySeo,
  schoolUrlCategoryKey,
  toSeoSlug,
  withTrailingSlash,
  type HomeSchoolCategory,
} from "@/lib/seo-slugs";
import {
  loadPublicWebsiteConfig,
  metadataFromWebsiteConfigForPath,
  schoolListingSEOForPath,
} from "@/lib/cms-metadata";
import { schoolDetailUrlPattern } from "@/lib/cms-helpers";
import {
  canonicalTypedListingRedirect,
  DEFAULT_LISTING_SLUG_CONFIG,
  homeSchoolCategoryFromListingSlug,
  type ListingSlugConfig,
} from "@/lib/listing-slugs";
import { loadListingSlugs } from "@/lib/load-listing-slugs";
import SchoolProfile, { schoolProfilePath } from "@/components/SchoolProfile";
import SchoolDiscovery from "@/components/SchoolDiscovery";
import { listingCopy, pageMetadata } from "@/lib/seo";
import { boardListingPath, indiaRegionBoardListingPath, indiaRegionListingPath, placeListingPath, schoolDirectoryPath, schoolSearchPath, withCategorySegment } from "@/lib/school-urls";
import { isSchoolSectionId, schoolSectionPath, schoolSectionSeo, type SchoolSectionId } from "@/lib/school-sections";
import { breadcrumbJsonLd } from "@/lib/structured-data";
import JsonLd from "@/components/JsonLd";
import { indiaRegionBySlug } from "@/lib/india-regions";
import { publicSchoolImageUrl } from "@/lib/school-media";
import CMSPageRenderer from "@/components/CMSPageRenderer";
import {
  isSchoolProfileSegmentPath,
  profileSegmentsWithoutTypeSuffix,
  schoolGeographyMatchesProfilePath,
  schoolSlugFromProfileSegments,
  schoolSlugMatchesProfilePath,
} from "@/lib/school-profile-route";

export const dynamic = "force-dynamic";

type Place = { country: CountryListItem; state?: StateListItem; city?: CityListItem; location?: LocationListItem };
type PlaceListingCategory = HomeSchoolCategory | "day-boarding-school";
type Props = {
  params: { segments?: string[] };
  searchParams?: Record<string, string | string[] | undefined> & {
    type?: string;
    home_category?: string;
  };
};

function configuredCmsPageForPath(
  segments: string[],
  config: Awaited<ReturnType<typeof loadPublicWebsiteConfig>>,
) {
  if (!config) return null;
  const requestedPath = withTrailingSlash(`/${segments.join("/")}`);
  return config.cms_pages?.find(({ slug, url_pattern }) => {
    const route = withTrailingSlash(url_pattern.split("{slug}").join(toSeoSlug(slug)));
    return route === requestedPath;
  }) ?? null;
}

function listingSeo(category?: HomeSchoolCategory | "day-boarding-school" | null) {
  const categoryKey = category === "day-school"
    ? "DAY_SCHOOLS"
    : category === "day-boarding-school"
      ? "DAY_BOARDING_SCHOOLS"
      : category === "residential-school"
        ? "BOARDING_SCHOOLS"
        : "";
  return schoolCategorySeo(categoryKey);
}

function placeBreadcrumbs(
  place: Place,
  category?: PlaceListingCategory,
  listingSlugs: ListingSlugConfig = DEFAULT_LISTING_SLUG_CONFIG,
) {
  const country = toSeoSlug(place.country.slug);
  const items = [
    { name: "Home", url: "/" },
    { name: place.country.country_name, url: withTrailingSlash(`/${country}`) },
  ];
  if (place.state) {
    const state = toSeoSlug(place.state.slug);
    items.push({ name: place.state.state_name, url: withTrailingSlash(`/${country}/${state}`) });
    if (place.city) {
      const city = toSeoSlug(place.city.slug);
      items.push({ name: place.city.city_name, url: withTrailingSlash(`/${country}/${state}/${city}`) });
      if (place.location) {
        items.push({
          name: place.location.location_name,
          url: withTrailingSlash(`/${country}/${state}/${city}/${toSeoSlug(place.location.slug)}`),
        });
      }
    }
  }
  if (category) {
    items.push({
      name: category === "day-school"
        ? "Day Schools"
        : category === "day-boarding-school"
          ? "Day Boarding Schools"
          : "Boarding Schools",
      url: placeListingHref(place, category, listingSlugs),
    });
  }
  return items;
}

async function resolvePlace(slugs: string[]): Promise<Place> {
  const [countrySlug, stateSlug, citySlug, localitySlug] = slugs;
  const countries = await fetchAllPages(await geography.countries());
  const country = countries.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(countrySlug));
  if (!country) notFound();
  if (!stateSlug) return { country };
  const states = await fetchAllPages(await geography.statesOf(country.country_id));
  const state = states.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(stateSlug) && row.country_id === country.country_id);
  if (!state) notFound();
  if (!citySlug) return { country, state };
  const cities = await fetchAllPages(await geography.citiesOf(state.state_id));
  const city = cities.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(citySlug) && row.state_id === state.state_id);
  if (!city) notFound();
  if (!localitySlug) return { country, state, city };
  const locations = await fetchAllPages(await geography.locationsOf(city.city_id));
  const location = locations.find((row) => row.status && toSeoSlug(row.slug) === toSeoSlug(localitySlug) && row.city_id === city.city_id);
  if (!location) notFound();
  return { country, state, city, location };
}

async function resolveTypes(typeSlug?: string): Promise<SchoolTypeListItem[]> {
  const allTypes = (await fetchAllPages(await schools.types())).filter((row) => row.status);
  const category = typeSlug === "full-boarding-school"
    ? "boarding-school"
    : typeSlug === "boarding-schools"
      ? "residential-school"
      : typeSlug ?? "day-school";
  const types = allTypes.filter((row) => schoolTypeCategory(row.type_code, row.slug, row.type_name) === category);
  if (types.length) return types;
  if (category === "residential-school") {
    const residential = allTypes.filter((row) => {
      const resolved = schoolTypeCategory(row.type_code, row.slug, row.type_name);
      return resolved === "boarding-school" || resolved === "day-boarding-school";
    });
    if (residential.length) return residential;
  }
  notFound();
}

async function resolveHomeTypes(category: HomeSchoolCategory): Promise<SchoolTypeListItem[]> {
  const allTypes = (await fetchAllPages(await schools.types())).filter((row) => row.status);
  const ids = new Set(homeSchoolTypeIds(allTypes, category));
  const types = allTypes.filter((type) => ids.has(type.school_type_id));
  if (!types.length) notFound();
  return types;
}

function isHomeSchoolCategory(
  category: PlaceListingCategory | null | undefined,
): category is HomeSchoolCategory {
  return category === "day-school" || category === "residential-school";
}

async function resolveListingTypes(category: PlaceListingCategory): Promise<SchoolTypeListItem[]> {
  if (category === "day-boarding-school") return resolveTypes("day-boarding-school");
  return resolveHomeTypes(category);
}

function discoveryHomeCategory(
  category: PlaceListingCategory | null | undefined,
): HomeSchoolCategory | undefined {
  return isHomeSchoolCategory(category) ? category : undefined;
}

async function findActiveBoard(slug: string): Promise<BoardListItem | undefined> {
  const boards = await fetchAllPages(await schools.boards());
  return boards.find(
    (row) =>
      row.status &&
      [row.slug, row.board_code, row.board_name].some(
        (value) => toSeoSlug(value) === toSeoSlug(slug),
      ),
  );
}

function schoolRoutePath(
  school: SchoolDetail,
  section?: SchoolSectionId,
  enquiry = false,
) {
  const profilePath = schoolProfilePath(school);
  if (enquiry) return `${profilePath}enquiry/`;
  return schoolSectionPath(profilePath, section);
}

function legacyBoardSlug(segment: string | undefined): string | undefined {
  if (!segment) return undefined;
  const prefix = /^board(?:=|%3d)/i;
  return prefix.test(segment) ? segment.replace(prefix, "") : undefined;
}

/**
 * Legacy `?type=` values map onto the two canonical listing families. Day
 * Boarding belongs to both families, so it resolves to the day-school family —
 * matching `homeSchoolCategoryForIds` on the client.
 */
function singleSearchParam(value?: string | string[]): string | undefined {
  return Array.isArray(value) ? value[0] : value;
}

function legacyTypeCategory(value?: string): HomeSchoolCategory | null {
  if (!value) return null;
  if (value === "day-school" || value === "day-boarding-school") return "day-school";
  return homeSchoolCategoryFromValue(value);
}

/** Legacy query keys that used to encode the day/boarding listing category. */
const LEGACY_CATEGORY_KEYS = ["category", "home_category", "type"] as const;

function hasLegacyCategoryParam(searchParams: Props["searchParams"]): boolean {
  return LEGACY_CATEGORY_KEYS.some((key) => searchParams?.[key] !== undefined);
}

/** Day/boarding selection carried by a legacy query string, if any. */
function requestedListingCategory(searchParams: Props["searchParams"]): HomeSchoolCategory | null {
  return (
    legacyTypeCategory(singleSearchParam(searchParams?.type)) ??
    homeSchoolCategoryFromValue(singleSearchParam(searchParams?.category)) ??
    homeSchoolCategoryFromValue(searchParams?.home_category)
  );
}

/**
 * Canonical URL for a typed listing. The day/boarding category becomes the
 * trailing path segment (`day-schools` / `boarding-schools`) and every
 * unrelated filter (board, gender, fees…) is preserved.
 */
function listingRedirectTarget(
  path: string,
  category: PlaceListingCategory | null,
  searchParams: Props["searchParams"],
  listingSlugs: ListingSlugConfig,
): string {
  const query = new URLSearchParams();
  Object.entries(searchParams ?? {}).forEach(([key, value]) => {
    if (
      value === undefined ||
      (LEGACY_CATEGORY_KEYS as readonly string[]).includes(key) ||
      (category === "day-boarding-school" && key === "school_type")
    ) return;
    (Array.isArray(value) ? value : [value]).forEach((item) => query.append(key, item));
  });
  const base = category === "day-boarding-school"
    ? withTrailingSlash(`${path}/${listingSlugs.dayBoarding}`)
    : withCategorySegment(path, category, listingSlugs);
  const qs = query.toString();
  return qs ? `${base}${base.includes("?") ? "&" : "?"}${qs}` : base;
}

function requestedListingPath(segments: string[]): string {
  return withTrailingSlash(`/${segments.join("/")}`);
}

function placePath(place: Place) {
  return [place.country.slug, place.state?.slug, place.city?.slug, place.location?.slug].filter(Boolean).map((slug) => toSeoSlug(slug!)).join("/");
}

function placeListingHref(
  place: Place,
  category: PlaceListingCategory | null | undefined,
  listingSlugs: ListingSlugConfig,
): string {
  return placeListingPath(
    {
      countrySlug: place.country.slug,
      stateSlug: place.state?.slug,
      citySlug: place.city?.slug,
      locationSlug: place.location?.slug,
      category,
    },
    listingSlugs,
  );
}

function placeLabel(place: Place) {
  return place.location?.location_name ?? place.city?.city_name ?? place.state?.state_name ?? place.country.country_name;
}

function relatedSearchesFor(
  place: Place,
  options: { currentCategory?: PlaceListingCategory | null; includeBase?: boolean },
  listingSlugs: ListingSlugConfig = DEFAULT_LISTING_SLUG_CONFIG,
) {
  if (options.currentCategory) return [];
  const label = placeLabel(place);
  const base = `/${placePath(place)}`;
  const candidates: { label: string; href: string }[] = [];
  if (options.includeBase ?? true) candidates.push({ label: `Schools in ${label}`, href: base });
  const categories: { category: HomeSchoolCategory; label: string }[] = [
    { category: "day-school", label: "Day Schools" },
    { category: "residential-school", label: "Boarding Schools" },
  ];
  for (const option of categories) {
    candidates.push({
      label: `${option.label} in ${label}`,
      href: withCategorySegment(`/${placePath(place)}`, option.category, listingSlugs),
    });
  }
  const seen = new Set<string>();
  return candidates.filter((item) => (seen.has(item.href) ? false : (seen.add(item.href), true)));
}

/** Accept section-first canonical paths and trailing-section legacy URLs. */
function splitSchoolSection(segments: string[]): { schoolSegments: string[]; section?: SchoolSectionId } {
  const canonicalSection = segments[1]?.toLowerCase();
  if (canonicalSection && isSchoolSectionId(canonicalSection)) {
    return {
      schoolSegments: [segments[0]!, ...segments.slice(2)],
      section: canonicalSection,
    };
  }

  const candidate = segments[segments.length - 1]?.toLowerCase();
  if (candidate && isSchoolSectionId(candidate)) {
    return { schoolSegments: segments.slice(0, -1), section: candidate };
  }
  return { schoolSegments: segments };
}

/**
 * School profiles use [school-slug, localitySlug?, citySlug, stateSlug, countrySlug],
 * or legacy [countrySlug, stateSlug, citySlug, schoolSlug].
 * Six-segment paths with a type suffix are accepted only to redirect old URLs.
 */
function isLegacySchoolPathWithTypeSuffix(segments: string[]): boolean {
  const last = segments[segments.length - 1]?.toLowerCase().replace(/_/g, "-");
  return (
    segments.length === 6 &&
    ["boarding-school", "boarding-schools", "day-school", "day-schools"].includes(last ?? "")
  );
}

async function loadSchoolProfileForRequest(
  schoolSegments: string[],
  schoolSection: SchoolSectionId | undefined,
  enquiryRoute: boolean,
  selectedBoardId?: string,
): Promise<SchoolDetail | null> {
  const slug = schoolSlugFromProfileSegments(schoolSegments);
  if (!slug) return null;
  try {
    const school = await schools.bySlug(slug);
    if (!schoolSlugMatchesProfilePath(school, schoolSegments)) {
      redirect(schoolProfilePath(school));
    }
    if (!schoolGeographyMatchesProfilePath(school, schoolSegments)) {
      redirect(schoolProfilePath(school));
    }
    if (selectedBoardId) {
      redirect(schoolRoutePath(school, schoolSection, enquiryRoute));
    }
    return school;
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) return null;
    throw error;
  }
}

function schoolPageMetadata(
  school: SchoolDetail,
  section?: SchoolSectionId,
  urlPattern?: string,
): Metadata {
  const city = school.city_detail.city_name;
  const state = school.state_detail.state_name;
  const boards = school.boards_detail.map((board) => board.board_name);
  const types = school.school_types_detail.map((type) =>
    schoolTypeLabel(type.type_code, type.slug, type.type_name),
  );
  const schoolSummary = school.tagline || school.about?.replace(/\s+/g, " ").trim();
  const schoolTypeText = types.length ? types.join(" and ").toLowerCase() : "school";
  const description = (
    schoolSummary
      ? `${school.school_name} is a ${schoolTypeText} in ${city}, ${state}. ${schoolSummary}`
      : `Explore ${school.school_name}, a ${schoolTypeText} in ${city}, ${state}${boards.length ? `, following ${boards.join(" and ")}` : ""}. View fees, facilities and admissions information.`
  );
  const sectionCopy = schoolSectionSeo({
    schoolName: school.school_name,
    city,
    section,
    overviewDescription: description,
  });
  const cms = school.cms_seo;
  const customTitle = cms?.seo_title?.trim() || school.seo_title?.trim();
  const customDescription = cms?.meta_description?.trim() || school.seo_description?.trim();
  const categorySeo = schoolCategorySeo(
    schoolUrlCategoryKey(school.primary_url_category, school.school_types_detail),
  );
  const profilePath = schoolProfilePathFromSlugs({
    countrySlug: school.country_detail.slug,
    stateSlug: school.state_detail.slug,
    citySlug: school.city_detail.slug,
    localitySlug: school.location_detail?.slug,
    schoolSlug: school.slug,
    schoolName: school.school_name,
    schoolTypes: school.school_types_detail,
    primaryUrlCategory: school.primary_url_category,
    urlPattern,
  });
  const canonicalPath = cms?.canonical_path?.trim() || schoolSectionPath(profilePath, section);
  const robots = cms?.robots?.trim();
  const index = robots ? !robots.includes("noindex") : true;
  return pageMetadata({
    title: section ? sectionCopy.title : (customTitle || categorySeo?.seoTitle || sectionCopy.title),
    description: section
      ? sectionCopy.description
      : (customDescription || categorySeo?.metaDescription || sectionCopy.description),
    path: canonicalPath,
    index,
    image: publicSchoolImageUrl(school.school_image_url),
    keywords: [
      ...(school.seo_keywords ?? []),
      ...sectionCopy.keywords,
      ...boards.map((board) => `${board} schools in ${city}`),
      ...types.map((type) => `${type} in ${city}`),
    ],
  });
}

function requestedSchoolPath(segments: string[]): string {
  return withTrailingSlash(`/${segments.join("/")}`);
}

function unavailableMetadata(title: string): Metadata {
  return { title, robots: { index: false, follow: true } };
}

export async function generateMetadata({ params, searchParams }: Props): Promise<Metadata> {
  const segments = params.segments ?? [];
  const listingSlugs = await loadListingSlugs();
  const siteConfig = await loadPublicWebsiteConfig();
  const configuredListing = schoolListingSEOForPath(
    siteConfig,
    requestedSchoolPath(segments),
  );
  if (configuredListing) {
    const listingSEO = siteConfig?.seo.items.find(
      (item) => item.path === configuredListing.path,
    );
    return metadataFromWebsiteConfigForPath(
      siteConfig,
      configuredListing.path,
      {
        title: typeof listingSEO?.title === "string" ? listingSEO.title : undefined,
        description:
          typeof listingSEO?.description === "string"
            ? listingSEO.description
            : undefined,
        keywords:
          typeof listingSEO?.keywords === "string"
            ? listingSEO.keywords.split(",").map((keyword) => keyword.trim()).filter(Boolean)
            : undefined,
      },
    );
  }
  const enquiryRoute = segments[segments.length - 1]?.toLowerCase() === "enquiry";
  if (segments[segments.length - 1]?.toLowerCase() === "sitemap.xml") {
    return { title: "Sitemap | BoardingEdu", robots: { index: false, follow: true } };
  }
  if (segments[0] === "schools" && segments[1] === "search" && segments.length === 3) {
    return {
      title: `School search: ${segments[2]?.replace(/-/g, " ")} | BoardingEdu`,
      description: "Search schools by name, location, board, and other details.",
      robots: { index: false, follow: true },
      alternates: { canonical: `/schools/search/${toSeoSlug(segments[2] ?? "")}/` },
    };
  }
  if (segments.length > 1) {
    const requestedBoards = segments[0]!.split(",").filter(Boolean);
    const matchedBoards = await Promise.all(requestedBoards.map(findActiveBoard));
    const category = homeSchoolCategoryFromValue(segments[segments.length - 1]);
    if (requestedBoards.length && matchedBoards.every(Boolean) && (category || segments.length === 2)) {
      const boards = matchedBoards.filter((board): board is BoardListItem => Boolean(board));
      const categoryLabel = category === "day-school"
        ? "Day schools"
        : category
          ? "Boarding schools"
          : "Schools";
      const boardNames = boards.map((board) => board.board_name).join(", ");
      return pageMetadata({
        title: `${boardNames} ${categoryLabel} | BoardingEdu`,
        description: `Explore ${boardNames} ${categoryLabel.toLowerCase()} and compare school details.`,
        path: `/${segments.join("/")}`,
        keywords: boards.map((board) => `${board.board_name} schools`),
      });
    }
  }
  const boardMetaCategory = homeSchoolCategoryFromListingSlug(segments[2], listingSlugs);
  if (segments[0] === "board" && (segments.length === 2 || (segments.length === 3 && Boolean(boardMetaCategory)))) {
    try {
      const board = await findActiveBoard(segments[1]);
      if (board) {
        const homeCategory = boardMetaCategory ?? requestedListingCategory(searchParams);
        const categoryLabel = homeCategory === "day-school"
          ? "Day School"
          : homeCategory === "residential-school"
            ? "Boarding School"
            : undefined;
        const copy = listingCopy({ boardName: board.board_name, categoryLabel, place: "India" });
        return pageMetadata({
          title: copy.title,
          description: copy.description,
          path: boardListingPath(board.slug, homeCategory, listingSlugs),
          keywords: [board.board_name, `${board.board_name} schools in India`],
        });
      }
    } catch {
      return unavailableMetadata("School directory | BoardingEdu");
    }
    return unavailableMetadata("Education board not found | BoardingEdu");
  }
  const oldBoardSegment = segments.length === 1 ? segments[0] : undefined;
  const oldBoardSlug = oldBoardSegment
    ? legacyBoardSlug(oldBoardSegment) ?? oldBoardSegment
    : undefined;
  if (oldBoardSlug !== undefined) {
    try {
      const board = await findActiveBoard(oldBoardSlug);
      if (board) {
        const homeCategory = homeSchoolCategoryFromValue(searchParams?.home_category);
        const categoryLabel = homeCategory === "day-school"
          ? "Day School"
          : homeCategory
            ? "Boarding School"
            : undefined;
        const copy = listingCopy({ boardName: board.board_name, categoryLabel, place: "India" });
        return pageMetadata({
          title: copy.title,
          description: copy.description,
          path: `/${board.slug}`,
          keywords: [board.board_name, `${board.board_name} schools in India`],
        });
      }
    } catch {
      return unavailableMetadata("School directory | BoardingEdu");
    }
    if (legacyBoardSlug(oldBoardSegment)) {
      return unavailableMetadata("Education board not found | BoardingEdu");
    }
  }
  if (segments[0] === "schools" && segments.length === 1) {
    return pageMetadata({
      title: "School directory | BoardingEdu",
      description: "Explore and compare schools by location, education board, school type, and annual fees.",
      path: "/schools",
      keywords: ["school directory", "schools in India", "boarding schools", "day schools"],
    });
  }
  // Typed directory listing: /schools/{day-schools|boarding-schools}/.
  if (segments[0] === "schools" && segments.length === 2) {
    const directoryCategory = homeSchoolCategoryFromListingSlug(segments[1], listingSlugs);
    if (directoryCategory && directoryCategory !== "day-boarding-school") {
      const label = directoryCategory === "day-school" ? "Day School" : "Boarding School";
      const copy = listingCopy({ categoryLabel: label, place: "India" });
      const seo = listingSeo(directoryCategory);
      return pageMetadata({
        title: seo?.seoTitle || copy.title,
        description: seo?.metaDescription || copy.description,
        path: schoolDirectoryPath(directoryCategory, listingSlugs),
        keywords: [copy.heading, label, "schools in India"],
      });
    }
    if (!directoryCategory) {
      try {
        const [school, siteConfig] = await Promise.all([
          schools.bySlug(segments[1]!),
          loadPublicWebsiteConfig(),
        ]);
        return schoolPageMetadata(
          school,
          undefined,
          schoolDetailUrlPattern(siteConfig),
        );
      } catch {
        return unavailableMetadata("School profile | BoardingEdu");
      }
    }
  }
  const metadataRegion =
    segments[0]?.toLowerCase() === "india"
      ? indiaRegionBySlug(segments[1]?.toLowerCase())
      : undefined;
  const metadataRegionBoardRoute =
    metadataRegion &&
    segments[2]?.toLowerCase() === "board" &&
    (segments.length === 4 || segments.length === 5);
  if (
    metadataRegion &&
    (segments.length === 2 ||
      segments.length === 3 ||
      metadataRegionBoardRoute)
  ) {
    const boardSlugs = metadataRegionBoardRoute
      ? (segments[3] ?? "").split(",").filter(Boolean)
      : [];
    const matchedBoards = await Promise.all(boardSlugs.map(findActiveBoard));
    if (matchedBoards.some((board) => !board)) {
      return unavailableMetadata("School discovery | BoardingEdu");
    }
    const boards = matchedBoards.filter((board): board is BoardListItem => Boolean(board));
    const categoryIndex = metadataRegionBoardRoute ? 4 : 2;
    const category = segments.length > categoryIndex
      ? homeSchoolCategoryFromListingSlug(segments[categoryIndex], listingSlugs)
      : null;
    if (segments.length > categoryIndex && !category) {
      return unavailableMetadata("School discovery | BoardingEdu");
    }
    const label = category === "day-school"
      ? "Day School"
      : category === "day-boarding-school"
        ? "Day Boarding School"
        : category
          ? "Boarding School"
          : undefined;
    const boardName = boards.map((board) => board.board_name).join(", ");
    const copy = listingCopy({
      boardName: boardName || undefined,
      categoryLabel: label,
      place: metadataRegion.label,
    });
    const seo = listingSeo(category);
    const regionSubject = [
      boardName,
      label === "Day School"
        ? "day schools"
        : label === "Day Boarding School"
          ? "day boarding schools"
          : label === "Boarding School"
            ? "boarding schools"
            : "schools",
    ].filter(Boolean).join(" ");
    return pageMetadata({
      title: seo?.seoTitle || copy.title,
      description: seo?.metaDescription || `Browse ${regionSubject} across ${metadataRegion.label}. Compare fees, education boards, facilities, and admission information on BoardingEdu.`,
      path: boards.length
        ? indiaRegionBoardListingPath(metadataRegion.id, boards.map((board) => board.slug), category, listingSlugs)
        : indiaRegionListingPath(metadataRegion.id, category, listingSlugs),
      keywords: [copy.heading, metadataRegion.label, ...boards.map((board) => board.board_name), "schools in India"],
    });
  }
  const schoolRouteSegments = enquiryRoute ? segments.slice(0, -1) : segments;
  const { schoolSegments, section: schoolSection } = splitSchoolSection(schoolRouteSegments);
  const profileSlug = schoolSlugFromProfileSegments(schoolSegments);
  if (profileSlug) {
    try {
      const urlPattern = schoolDetailUrlPattern(siteConfig);
      return schoolPageMetadata(await schools.bySlug(profileSlug), schoolSection, urlPattern);
    } catch (error) {
      if (!(error instanceof ApiError && error.status === 404)) {
        return unavailableMetadata("School profile | BoardingEdu");
      }
    }
  }
  if (schoolSegments.length === 4 && ["boarding", "dayschool", "fullboarding"].includes(schoolSegments[2] ?? "")) {
    try {
      const urlPattern = schoolDetailUrlPattern(siteConfig);
      return schoolPageMetadata(await schools.bySlug(schoolSegments[3]!), schoolSection, urlPattern);
    } catch {
      return unavailableMetadata("School profile | BoardingEdu");
    }
  }
  const cmsRoute = configuredCmsPageForPath(segments, siteConfig);
  if (cmsRoute) {
    try {
      const page = await website.page(cmsRoute.slug);
      const configured = metadataFromWebsiteConfigForPath(siteConfig, `/${segments.join("/")}`, {
        title: page.seo_title || page.title,
        description: page.seo_description || page.description,
        keywords: page.seo_keywords?.split(",").map((keyword) => keyword.trim()).filter(Boolean),
      });
      return {
        ...configured,
        title: page.seo_title || page.title,
        description: page.seo_description || page.description,
        alternates: { canonical: page.canonical_url || `/${segments.join("/")}/` },
        robots: page.robots
          ? {
              index: !page.robots.includes("noindex"),
              follow: !page.robots.includes("nofollow"),
            }
          : configured.robots,
      };
    } catch {
      return unavailableMetadata("Page | BoardingEdu");
    }
  }
  const trailingCategory = homeSchoolCategoryFromListingSlug(segments[segments.length - 1], listingSlugs);
  const isDayBoardingListing = trailingCategory === "day-boarding-school";
  const category = trailingCategory === "day-boarding-school" ? null : trailingCategory;
  if (trailingCategory) {
    const placeSlugs = segments.slice(0, -1);
    try {
      const place = await resolvePlace(placeSlugs);
      const location = [place.location?.location_name, place.city?.city_name, place.state?.state_name, place.country.country_name].filter(Boolean).join(", ");
      const listingCategory: PlaceListingCategory = isDayBoardingListing
        ? "day-boarding-school"
        : category!;
      if (isDayBoardingListing) await resolveTypes("day-boarding-school");
      const label = listingCategory === "day-school"
        ? "Day School"
        : listingCategory === "day-boarding-school"
          ? "Day Boarding School"
          : "Boarding School";
      const copy = listingCopy({ categoryLabel: label, place: location });
      const seo = listingSeo(listingCategory);
      return pageMetadata({
        title: seo?.seoTitle || copy.title,
        description: seo?.metaDescription || copy.description,
        path: placeListingHref(place, listingCategory, listingSlugs),
        keywords: [copy.heading, location, label],
      });
    } catch {
      return unavailableMetadata("School discovery | BoardingEdu");
    }
  }
  const isHomePrefix = segments[0] === "home";
  const isLegacyTypePrefix = ["day-school", "residential-school"].includes(segments[0] ?? "");
  const slugs = isHomePrefix ? segments.slice(1) : isLegacyTypePrefix ? segments.slice(1, 5) : segments.slice(0, 4);
  if (!slugs.length) return { title: "BoardingEdu" };
  try {
    const place = await resolvePlace(slugs);
    const location = [place.location?.location_name, place.city?.city_name, place.state?.state_name, place.country.country_name].filter(Boolean).join(", ");
    const base = `${isHomePrefix && slugs.length === 1 ? "/home/" : "/"}${placePath(place)}`;
    const category = isLegacyTypePrefix
      ? homeSchoolCategoryFromValue(segments[0])
      : legacyTypeCategory(searchParams?.type);
    if (!category) {
      const copy = listingCopy({ place: location });
      return pageMetadata({
        title: copy.title,
        description: copy.description,
        path: base,
        keywords: [copy.heading, location],
      });
    }
    const label = category === "day-school" ? "Day School" : "Boarding School";
    const copy = listingCopy({ categoryLabel: label, place: location });
    const seo = listingSeo(category);
    return pageMetadata({
      title: seo?.seoTitle || copy.title,
      description: seo?.metaDescription || copy.description,
      path: base,
      keywords: [copy.heading, location, label],
    });
  } catch {
    return unavailableMetadata("School discovery | BoardingEdu");
  }
}

export default async function LocationRoute({ params, searchParams }: Props) {
  const segments = params.segments ?? [];
  const listingSlugs = await loadListingSlugs();
  const routeConfig = await loadPublicWebsiteConfig();
  const enquiryRoute = segments[segments.length - 1]?.toLowerCase() === "enquiry";
  if (segments[segments.length - 1]?.toLowerCase() === "sitemap.xml") {
    redirect("/sitemap.xml");
  }
  const configuredListing = schoolListingSEOForPath(
    routeConfig,
    requestedSchoolPath(segments),
  );
  if (configuredListing) {
    const listingTitle = routeConfig?.seo.items.find(
      (item) => item.path === configuredListing.path,
    )?.title;
    const category =
      configuredListing.listing_category === "DAY_SCHOOLS"
        ? "day-school"
        : configuredListing.listing_category === "BOARDING_SCHOOLS"
          ? "residential-school"
          : "day-boarding-school";
    const types = await resolveListingTypes(category);
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: "School directory", url: schoolDirectoryPath() },
      {
        name: typeof listingTitle === "string" && listingTitle
          ? listingTitle
          : "School listings",
        url: configuredListing.path,
      },
    ];
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <SchoolDiscovery
          initialFilter={{
            schoolTypes: types.map((type) => type.school_type_id),
            ...(category === "day-boarding-school"
              ? {}
              : { homeCategory: category }),
            ...(configuredListing.listing_board
              ? { boardIds: [configuredListing.listing_board] }
              : {}),
            ...(configuredListing.listing_gender
              ? { gender: configuredListing.listing_gender }
              : {}),
            ...(configuredListing.listing_academic_year_code
              ? { academicYear: configuredListing.listing_academic_year_code }
              : {}),
            ...(configuredListing.listing_ordering
              ? { ordering: configuredListing.listing_ordering }
              : {}),
          }}
          breadcrumbs={breadcrumbs}
        />
      </>
    );
  }
  const schoolRouteSegments = enquiryRoute ? segments.slice(0, -1) : segments;
  const legacyListingRedirect = canonicalTypedListingRedirect(schoolRouteSegments, listingSlugs);
  if (legacyListingRedirect) redirect(legacyListingRedirect);
  const { schoolSegments, section: schoolSection } = splitSchoolSection(schoolRouteSegments);
  if (segments.length > 1) {
    const requestedBoards = segments[0]!.split(",").filter(Boolean);
    const matchedBoards = await Promise.all(requestedBoards.map(findActiveBoard));
    const category = homeSchoolCategoryFromListingSlug(segments[segments.length - 1], listingSlugs);
    const hasCategory = Boolean(category) && category !== "day-boarding-school";
    if (
      requestedBoards.length &&
      matchedBoards.every(Boolean) &&
      (hasCategory || segments.length === 2)
    ) {
      const boards = matchedBoards.filter((board): board is BoardListItem => Boolean(board));
      const placeSegments = segments.slice(1, hasCategory ? -1 : undefined);
      const placeSlugs = new Set(placeSegments.map(toSeoSlug));
      const cityRows = await fetchAllPages(await geography.cities());
      const city = cityRows.find(
        (item) =>
          item.status &&
          (placeSlugs.has(toSeoSlug(item.slug)) || placeSlugs.has(toSeoSlug(item.city_name))),
      );
      const stateCity = cityRows.find(
        (item) =>
          item.status &&
          (placeSlugs.has(toSeoSlug(item.state_slug ?? "")) ||
            placeSlugs.has(toSeoSlug(item.state_name))),
      );
      const countryCity = cityRows.find(
        (item) =>
          item.status &&
          (placeSlugs.has(toSeoSlug(item.country_slug ?? "")) ||
            placeSlugs.has(toSeoSlug(item.country_name))),
      );
      const placeCity = city ?? stateCity ?? countryCity;
      const placeName = city?.city_name ?? stateCity?.state_name ?? countryCity?.country_name;
      const breadcrumbPlaceName = city
        ? `${city.city_name}, ${city.state_name}`
        : stateCity
          ? `${stateCity.state_name}, ${stateCity.country_name}`
          : countryCity?.country_name;
      const types = isHomeSchoolCategory(category) ? await resolveHomeTypes(category) : [];
      const breadcrumbs = [
        { name: "Home", url: "/" },
        { name: "School directory", url: schoolDirectoryPath(category, listingSlugs) },
        ...(breadcrumbPlaceName ? [{ name: breadcrumbPlaceName, url: `/${segments.join("/")}/` }] : []),
        {
          name: `${boards.map((board) => board.board_name).join(", ")} ${category === "day-school" ? "day" : category ? "boarding" : ""} schools`.replace(/\s+/g, " ").trim(),
          url: `/${segments.join("/")}/`,
        },
      ];
      return (
        <>
          <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
          <SchoolDiscovery
            initialFilter={{
              ...(city ? {
                country: city.country_id,
                state: city.state_id,
                city: city.city_id,
              } : stateCity ? {
                country: stateCity.country_id,
                state: stateCity.state_id,
              } : countryCity ? {
                country: countryCity.country_id,
              } : placeSegments.length ? {
                search: placeSegments.join(" "),
              } : {}),
              ...(placeCity ? { placeName } : {}),
              boardIds: boards.map((board) => board.board_id),
              ...(boards.length === 1 ? { boardSlug: boards[0]!.slug } : {}),
              schoolTypes: types.map((type) => type.school_type_id),
              homeCategory: discoveryHomeCategory(category),
            }}
            breadcrumbs={breadcrumbs}
          />
        </>
      );
    }
  }
  if (isSchoolProfileSegmentPath(schoolSegments) || isLegacySchoolPathWithTypeSuffix(schoolSegments)) {
    const profileSegments = profileSegmentsWithoutTypeSuffix(schoolSegments);
    const school = await loadSchoolProfileForRequest(
      profileSegments,
      schoolSection,
      enquiryRoute,
      singleSearchParam(searchParams?.board),
    );
    if (school) {
      return (
        <SchoolProfile
          key={school.school_id}
          school={school}
          initialSection={schoolSection ?? "overview"}
          initialEnquiryOpen={enquiryRoute}
          selectedBoardId={singleSearchParam(searchParams?.board)}
        />
      );
    }
  }
  const boardPathCategory = segments.length === 3
    ? homeSchoolCategoryFromListingSlug(segments[2], listingSlugs)
    : null;
  if (segments[0] === "board" && (segments.length === 2 || (segments.length === 3 && Boolean(boardPathCategory)))) {
    const board = await findActiveBoard(segments[1]);
    if (!board) notFound();
    const homeCategory = boardPathCategory ?? requestedListingCategory(searchParams);
    // Legacy `?category=`/`?home_category=`/`?type=` board links fold into the path URL.
    if (requestedListingPath(segments) !== boardListingPath(board.slug, homeCategory, listingSlugs) || hasLegacyCategoryParam(searchParams)) {
      redirect(listingRedirectTarget(`/board/${toSeoSlug(board.slug)}`, homeCategory, searchParams, listingSlugs));
    }
    const types = homeCategory ? await resolveListingTypes(homeCategory) : [];
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: "School directory", url: "/schools" },
      {
        name: `${board.board_name} ${homeCategory === "day-school" ? "Day" : homeCategory ? "Boarding" : ""} schools`.replace(/\s+/g, " ").trim(),
        url: boardListingPath(board.slug, homeCategory, listingSlugs),
      },
    ];
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <SchoolDiscovery
          initialFilter={{
            boardIds: [board.board_id],
            boardSlug: board.slug,
            schoolTypes: types.map((type) => type.school_type_id),
            homeCategory: discoveryHomeCategory(homeCategory),
          }}
          breadcrumbs={breadcrumbs}
        />
      </>
    );
  }
  if (segments[0] === "schools" && segments[1] === "search" && segments.length === 3) {
    const searchSlug = toSeoSlug(segments[2] ?? "");
    if (!searchSlug) redirect(schoolDirectoryPath());
    const searchQuery = searchSlug.replace(/-/g, " ");
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: "School directory", url: schoolDirectoryPath() },
      { name: `Search: ${searchQuery}`, url: `/schools/search/${searchSlug}/` },
    ];
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <SchoolDiscovery
          initialFilter={{ search: searchQuery }}
          breadcrumbs={breadcrumbs}
        />
      </>
    );
  }
  const legacyBoardSegment = segments.length === 1 ? segments[0] : undefined;
  const oldBoardSlug = legacyBoardSegment
    ? legacyBoardSlug(legacyBoardSegment) ?? legacyBoardSegment
    : undefined;
  if (oldBoardSlug !== undefined) {
    const board = await findActiveBoard(oldBoardSlug);
    if (board) {
      const category = homeSchoolCategoryFromValue(searchParams?.home_category);
      const types = category ? await resolveHomeTypes(category) : [];
      const breadcrumbs = [
        { name: "Home", url: "/" },
        { name: "School directory", url: schoolDirectoryPath(category) },
        {
          name: `${board.board_name} ${category === "day-school" ? "Day" : category ? "Boarding" : ""} schools`.replace(/\s+/g, " ").trim(),
          url: `/${legacyBoardSegment}/`,
        },
      ];
      return (
        <>
          <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
          <SchoolDiscovery
            initialFilter={{
              boardIds: [board.board_id],
              boardSlug: board.slug,
              schoolTypes: types.map((type) => type.school_type_id),
              homeCategory: category ?? undefined,
            }}
            breadcrumbs={breadcrumbs}
          />
        </>
      );
    }
    if (legacyBoardSlug(legacyBoardSegment)) notFound();
  }
  const directoryPathCategory = segments[0] === "schools" && segments.length === 2
    ? homeSchoolCategoryFromListingSlug(segments[1], listingSlugs)
    : null;
  if (segments[0] === "schools" && (segments.length === 1 || Boolean(directoryPathCategory))) {
    if (segments.length === 1) {
      const searchQuery = Array.isArray(searchParams?.search)
        ? searchParams.search[0]
        : searchParams?.search;
      if (searchQuery?.trim()) {
        const remainingParams = new URLSearchParams();
        Object.entries(searchParams ?? {}).forEach(([key, value]) => {
          if (key === "search" || value === undefined) return;
          (Array.isArray(value) ? value : [value]).forEach((item) => {
            remainingParams.append(key, item);
          });
        });
        const query = remainingParams.toString();
        redirect(`${schoolSearchPath(searchQuery)}${query ? `?${query}` : ""}`);
      }
    }
    const category = directoryPathCategory === "day-boarding-school"
      ? null
      : (directoryPathCategory ?? requestedListingCategory(searchParams));
    // Legacy `?category=`/`?home_category=`/`?type=` directory links fold into the path URL.
    if (requestedListingPath(segments) !== schoolDirectoryPath(category, listingSlugs) || hasLegacyCategoryParam(searchParams)) {
      redirect(listingRedirectTarget("/schools", category, searchParams, listingSlugs));
    }
    const types = category ? await resolveHomeTypes(category) : [];
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: "School directory", url: "/schools" },
    ];
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <SchoolDiscovery
          initialFilter={{
            schoolTypes: types.map((type) => type.school_type_id),
            homeCategory: category ?? undefined,
          }}
          breadcrumbs={breadcrumbs}
        />
      </>
    );
  }
  if (segments[0] === "home" && segments.length === 1) {
    const homeCategory = searchParams?.home_category;
    const category = homeSchoolCategoryFromValue(homeCategory);
    if (category) redirect(schoolDirectoryPath(category, listingSlugs));
    if (!searchParams?.type) return <SchoolDiscovery />;
    const types = await resolveTypes(searchParams.type);
    return <SchoolDiscovery initialFilter={{ schoolTypes: types.map((type) => type.school_type_id) }} />;
  }

  // Keep the legacy /schools/{school-slug}/ route usable without redirecting.
  if (segments[0] === "schools" && segments.length === 2) {
    try {
      const school = await schools.bySlug(segments[1]!);
      return (
        <SchoolProfile
          key={school.school_id}
          school={school}
          initialSection={schoolSection ?? "overview"}
          initialEnquiryOpen={enquiryRoute}
          selectedBoardId={singleSearchParam(searchParams?.board)}
        />
      );
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) notFound();
      throw error;
    }
  }

  const regionalSlug = segments[0]?.toLowerCase() === "india"
    ? segments[1]?.toLowerCase()
    : undefined;
  const region = indiaRegionBySlug(regionalSlug);
  const regionBoardRoute =
    region &&
    segments[2]?.toLowerCase() === "board" &&
    (segments.length === 4 || segments.length === 5);
  if (
    region &&
    (segments.length === 2 || segments.length === 3 || regionBoardRoute)
  ) {
    const boardSlugs = regionBoardRoute
      ? (segments[3] ?? "").split(",").filter(Boolean)
      : [];
    const matchedBoards = await Promise.all(boardSlugs.map(findActiveBoard));
    if (matchedBoards.some((board) => !board)) notFound();
    const selectedBoards = matchedBoards.filter((board): board is BoardListItem => Boolean(board));
    const categoryIndex = regionBoardRoute ? 4 : 2;
    const pathCategory = segments.length > categoryIndex
      ? homeSchoolCategoryFromListingSlug(segments[categoryIndex], listingSlugs)
      : null;
    if (segments.length > categoryIndex && !pathCategory) notFound();
    const category = pathCategory ?? requestedListingCategory(searchParams);

    const countries = await fetchAllPages(await geography.countries());
    const india = countries.find(
      (country) => country.status && toSeoSlug(country.slug || country.country_name) === "india",
    );
    if (!india) notFound();

    const types = category ? await resolveListingTypes(category) : [];
    const basePath = selectedBoards.length
      ? `/india/${region.slug}/board/${selectedBoards.map((board) => toSeoSlug(board.slug)).join(",")}`
      : `/india/${region.slug}`;
    const canonicalPath = withCategorySegment(basePath, category, listingSlugs);
    // Legacy `?category=`/`?home_category=`/`?type=` region links fold into the path URL.
    if (requestedListingPath(segments) !== canonicalPath || hasLegacyCategoryParam(searchParams)) {
      redirect(listingRedirectTarget(basePath, category, searchParams, listingSlugs));
    }
    const breadcrumbs = [
      { name: "Home", url: "/" },
      { name: india.country_name, url: withTrailingSlash(`/${toSeoSlug(india.slug)}`) },
      { name: region.label, url: indiaRegionListingPath(region.id, null, listingSlugs) },
    ];
    if (selectedBoards.length) {
      breadcrumbs.push({
        name: selectedBoards.map((board) => board.board_name).join(", "),
        url: canonicalPath,
      });
    }
    if (category) {
      breadcrumbs.push({
        name: category === "day-school"
          ? "Day Schools"
          : category === "day-boarding-school"
            ? "Day Boarding Schools"
            : "Boarding Schools",
        url: canonicalPath,
      });
    }
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <SchoolDiscovery
          initialFilter={{
            country: india.country_id,
            region: region.id,
            placeName: region.label,
            boardIds: selectedBoards.map((board) => board.board_id),
            ...(selectedBoards.length === 1 ? { boardSlug: selectedBoards[0]!.slug } : {}),
            schoolTypes: types.map((type) => type.school_type_id),
            homeCategory: discoveryHomeCategory(category),
          }}
          breadcrumbs={breadcrumbs}
        />
      </>
    );
  }

  if (schoolSegments.length === 4 && ["boarding", "dayschool", "fullboarding"].includes(schoolSegments[2] ?? "")) {
    try {
      const school = await schools.bySlug(schoolSegments[3]!);
      const expectedPath = schoolRoutePath(school, schoolSection, enquiryRoute);
      if (requestedSchoolPath(segments) !== expectedPath) {
        redirect(expectedPath);
      }
      return (
        <SchoolProfile
          key={school.school_id}
          school={school}
          initialSection={schoolSection ?? "overview"}
          initialEnquiryOpen={enquiryRoute}
          selectedBoardId={singleSearchParam(searchParams?.board)}
        />
      );
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) notFound();
      throw error;
    }
  }

  // Legacy /day-school/... and /residential-school/... listings fold into the
  // canonical /{place}/{day-school|boarding-school}/ form.
  if (["day-school", "residential-school"].includes(schoolSegments[0] ?? "") && (schoolSegments.length === 4 || schoolSegments.length === 5)) {
    if (schoolSegments.length === 5) {
      try {
        const school: SchoolDetail = await schools.bySlug(schoolSegments[4]!);
        const expectedPath = schoolRoutePath(school, schoolSection, enquiryRoute);
        if (requestedSchoolPath(segments) !== expectedPath) {
          redirect(expectedPath);
        }
        return (
          <SchoolProfile
            key={school.school_id}
            school={school}
            initialSection={schoolSection ?? "overview"}
            initialEnquiryOpen={enquiryRoute}
            selectedBoardId={singleSearchParam(searchParams?.board)}
          />
        );
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 404)) throw error;
      }
    }
    const place = await resolvePlace(schoolSegments.slice(1, 5));
    const category: HomeSchoolCategory = schoolSegments[0] === "day-school" ? "day-school" : "residential-school";
    redirect(withCategorySegment(`/${placePath(place)}`, category, listingSlugs));
  }

  // Place landing pages: /home/country, /country/state[/city[/locality]],
  // optionally suffixed with a school-category path segment.
  const cmsRoute = configuredCmsPageForPath(segments, routeConfig);
  if (cmsRoute) return <CMSPageRenderer slug={cmsRoute.slug} fallback={null} />;
  const isHomePrefix = segments[0] === "home";
  const rawSlugs = isHomePrefix ? segments.slice(1) : segments;
  const trailingListed = homeSchoolCategoryFromListingSlug(rawSlugs[rawSlugs.length - 1], listingSlugs);
  const trailingDayBoarding = trailingListed === "day-boarding-school";
  const trailingCategory = trailingListed === "day-boarding-school" ? null : trailingListed;
  const slugs = trailingListed ? rawSlugs.slice(0, -1) : rawSlugs;
  if (slugs.length >= 1 && slugs.length <= 4) {
    // Historical /country/state/city/school-slug links continue to resolve first.
    if (!isHomePrefix && slugs.length === 4) {
      try {
        const school = await schools.bySlug(slugs[3]);
        redirect(schoolProfilePath(school));
      } catch (error) {
        if (!(error instanceof ApiError && error.status === 404)) throw error;
      }
    }
    const place = await resolvePlace(slugs);
    const requestedType: PlaceListingCategory | null = trailingDayBoarding
      ? "day-boarding-school"
      : trailingCategory ?? requestedListingCategory(searchParams);
    const canonicalPath = placeListingHref(place, requestedType, listingSlugs);
    if (requestedListingPath(segments) !== canonicalPath || hasLegacyCategoryParam(searchParams)) {
      redirect(listingRedirectTarget(`/${placePath(place)}`, requestedType, searchParams, listingSlugs));
    }
    const types = requestedType === "day-boarding-school"
      ? await resolveTypes("day-boarding-school")
      : requestedType
        ? await resolveHomeTypes(requestedType)
        : [];
    const breadcrumbs = placeBreadcrumbs(place, requestedType ?? undefined, listingSlugs);
    return (
      <>
        <JsonLd data={breadcrumbJsonLd(breadcrumbs)} />
        <SchoolDiscovery
          breadcrumbs={breadcrumbs}
          relatedSearches={relatedSearchesFor(place, { currentCategory: requestedType, includeBase: false }, listingSlugs)}
          initialFilter={{
            country: place.country.country_id,
            state: place.state?.state_id,
            city: place.city?.city_id,
            location: place.location?.location_id,
            placeName: place.location?.location_name ?? place.city?.city_name ?? place.state?.state_name ?? place.country.country_name,
            place: {
              countrySlug: place.country.slug ?? place.country.country_name,
              stateSlug: place.state?.slug ?? place.state?.state_name,
              citySlug: place.city?.slug ?? place.city?.city_name,
              locationSlug: place.location?.slug ?? place.location?.location_name,
            },
            schoolTypes: types.map((type) => type.school_type_id),
            homeCategory: requestedType === "day-boarding-school" ? undefined : requestedType ?? undefined,
          }}
        />
      </>
    );
  }
  notFound();
}