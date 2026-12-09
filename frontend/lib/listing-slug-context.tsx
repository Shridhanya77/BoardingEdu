"use client";

import { createContext, useContext, useMemo, type ReactNode } from "react";
import { useWebsiteConfig } from "@/lib/website-config";
import {
  DEFAULT_LISTING_SLUG_CONFIG,
  listingSlugConfigFromWebsite,
  type ListingSlugConfig,
} from "@/lib/listing-slugs";

const ListingSlugContext = createContext<ListingSlugConfig>(DEFAULT_LISTING_SLUG_CONFIG);

export function ListingSlugProvider({ children }: { children: ReactNode }) {
  const config = useWebsiteConfig();
  const slugs = useMemo(() => listingSlugConfigFromWebsite(config), [config]);
  return <ListingSlugContext.Provider value={slugs}>{children}</ListingSlugContext.Provider>;
}

export function useListingSlugConfig(): ListingSlugConfig {
  return useContext(ListingSlugContext);
}