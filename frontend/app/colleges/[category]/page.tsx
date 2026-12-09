import type { Metadata } from "next";
import { notFound } from "next/navigation";
import CollegeCategoryPage from "@/components/college/CollegeCategoryPage";
import { cmsMetadataForPath } from "@/lib/cms-metadata";

const ALLOWED = new Set(["engineering", "management"]);

type Props = { params: { category: string } };

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const category = params.category?.toLowerCase();
  if (!ALLOWED.has(category)) {
    return { title: "Not found | BoardingEdu", robots: { index: false, follow: false } };
  }
  const path = `/colleges/${category}/`;
  const fallbacks =
    category === "engineering"
      ? {
          title: "Engineering colleges | BoardingEdu",
          description: "Explore engineering colleges across India on BoardingEdu.",
        }
      : {
          title: "Management colleges | BoardingEdu",
          description: "Explore management and business colleges on BoardingEdu.",
        };
  return cmsMetadataForPath(path, fallbacks);
}

export default function CollegeCategoryRoute({ params }: Props) {
  const category = params.category?.toLowerCase();
  if (!ALLOWED.has(category)) notFound();
  return <CollegeCategoryPage categorySlug={category} />;
}