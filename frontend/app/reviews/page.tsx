import type { Metadata } from "next";
import ReviewsCollection from "@/components/ReviewsCollection";
import { cmsMetadataForPath, loadPublicWebsiteConfig } from "@/lib/cms-metadata";
import { cmsText } from "@/lib/cms-helpers";

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadataForPath("/reviews/", {
    title: "School Reviews & Ratings | BoardingEdu",
    description:
      "Read published parent reviews and ratings for schools across India. Explore school experiences, compare ratings, and find the right school for your family.",
  });
}

export default async function ReviewsPage() {
  const config = await loadPublicWebsiteConfig();
  return (
    <ReviewsCollection
      mode="page"
      heading={cmsText(config, "reviews.page.heading", "School reviews and ratings")}
      description={cmsText(
        config,
        "reviews.page.description",
        "Explore published reviews shared by parents about schools across India.",
      )}
    />
  );
}
