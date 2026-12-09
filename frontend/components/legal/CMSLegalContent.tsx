"use client";

import { type ReactNode } from "react";
import { useWebsiteLegal } from "@/lib/website-config";

type Props = {
  slug: string;
  fallbackTitle: string;
  fallbackUpdated: string;
  fallback: ReactNode;
};

export default function CMSLegalContent({
  slug,
  fallbackUpdated,
  fallback,
}: Props) {
  void fallbackUpdated;
  const document = useWebsiteLegal(slug);

  if (!document) {
    return (
      <>{fallback}</>
    );
  }

  return (
    <>
      <div className="legal-page__content">
        {document.content.split(/\n{2}/).filter(Boolean).map((paragraph, index) => (
          <p key={index}>{paragraph}</p>
        ))}
      </div>
    </>
  );
}
