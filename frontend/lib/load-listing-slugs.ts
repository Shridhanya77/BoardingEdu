import { loadPublicWebsiteConfig } from "@/lib/cms-metadata";
import { listingSlugConfigFromWebsite } from "@/lib/listing-slugs";

export async function loadListingSlugs() {
  return listingSlugConfigFromWebsite(await loadPublicWebsiteConfig());
}