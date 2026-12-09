"use client";

import type { ElementType, ReactNode } from "react";
import { cmsText, useWebsiteConfig } from "@/lib/website-config";

export default function CmsText({
  token,
  fallback,
  as,
  className,
  children,
}: {
  token: string;
  fallback: string;
  as?: ElementType;
  className?: string;
  children?: ReactNode;
}) {
  const config = useWebsiteConfig();
  const Tag = as || "span";
  return (
    <Tag className={className} data-cms-key={token}>
      {children ?? cmsText(config, token, fallback)}
    </Tag>
  );
}