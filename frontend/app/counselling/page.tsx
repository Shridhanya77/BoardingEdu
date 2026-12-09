import type { Metadata } from "next";
import CounsellingSection from "@/components/home/CounsellingSection";
import { cmsMetadataForPath } from "@/lib/cms-metadata";

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadataForPath("/counselling/", {
    title: "Free admission counselling | BoardingEdu",
    description: "Request free school admission counselling from BoardingEdu.",
  });
}

export default function CounsellingPage() {
  return <CounsellingSection />;
}
