import type { Metadata } from "next";
import LegalPage from "@/components/legal/LegalPage";
import { cmsMetadataForPath } from "@/lib/cms-metadata";

export async function generateMetadata(): Promise<Metadata> {
  return cmsMetadataForPath("/cookies/", {
    title: "Cookie Policy | BoardingEdu",
    description: "How BoardingEdu uses cookies and similar storage to keep search preferences and measure directory use.",
  });
}

export default function CookiesPage() {
  return (
    <LegalPage title="Cookie Policy" updated="19 October 2026">
      <p>
        BoardingEdu uses necessary cookies and browser storage to keep location preferences, comparison
        selections, and login session data. Optional analytics storage is used only after you accept
        the consent prompt.
      </p>
      <p>
        You can clear stored data from your browser settings at any time.
      </p>
    </LegalPage>
  );
}
