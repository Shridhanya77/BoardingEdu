import type { Metadata } from "next";
import FeeCalculator from "@/components/FeeCalculator";
import { cmsMetadataForPath } from "@/lib/cms-metadata";

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadataForPath("/fee-calculator/", {
    title: "School Fee Calculator | BoardingEdu",
    description: "Compare current published school fees by grade and school type. Variable charges are clearly marked.",
  });
}

export default function FeeCalculatorPage() {
  return <FeeCalculator />;
}
