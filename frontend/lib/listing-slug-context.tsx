"use client";

import { createContext, useContext, useMemo, type ReactNode } from "react";
import { useWebsiteConfig } from "@/lib/website-config";
import {
  DEFAULT_LISTING_SLUG_CONFIG,
  listingSlugConfigFromWebsite,
  type ListingSlugConfig,
} from "@/lib/listing-slugs";
import { DEFAULT_SCHOOL_DETAIL_URL_PATTERN } from "@/lib/seo-slugs";
import { schoolDetailUrlPattern } from "@/lib/cms-helpers";

const ListingSlugContext = createContext<ListingSlugConfig>(DEFAULT_LISTING_SLUG_CONFIG);
const SchoolDetailUrlPatternContext = createContext(DEFAULT_SCHOOL_DETAIL_URL_PATTERN);

export function ListingSlugProvider({ children }: { children: ReactNode }) {
  const config = useWebsiteConfig();
  const slugs = useMemo(() => listingSlugConfigFromWebsite(config), [config]);
  const profileUrlPattern =
    schoolDetailUrlPattern(config) ?? DEFAULT_SCHOOL_DETAIL_URL_PATTERN;
  return (
    <ListingSlugContext.Provider value={slugs}>
      <SchoolDetailUrlPatternContext.Provider value={profileUrlPattern}>
        {children}
      </SchoolDetailUrlPatternContext.Provider>
    </ListingSlugContext.Provider>
  );
}

export function useListingSlugConfig(): ListingSlugConfig {
  return useContext(ListingSlugContext);
}

export function useSchoolDetailUrlPattern(): string {
  return useContext(SchoolDetailUrlPatternContext);
}