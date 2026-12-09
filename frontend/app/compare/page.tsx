import type { Metadata } from "next";
import ComparePage from "@/components/search/ComparePage";
import { cmsMetadataForPath } from "@/lib/cms-metadata";

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadataForPath("/compare", {
    title: "Compare Schools | BoardingEdu",
    description:
      "Compare selected day and boarding schools side by side, including boards, fees, and location details.",
    keywords: ["compare schools", "school comparison"],
  });
}

export default function CompareSchoolsRoute({
  searchParams,
}: {
  searchParams?: { source?: string | string[] };
}) {
  const source = Array.isArray(searchParams?.source)
    ? searchParams.source[0]
    : searchParams?.source;
  return <ComparePage shortlistOnly={source === "shortlist"} />;
}
