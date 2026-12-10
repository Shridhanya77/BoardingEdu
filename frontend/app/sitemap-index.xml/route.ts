import { NextResponse } from "next/server";
import { getSitemapPageCount } from "@/lib/sitemap-data";
import { SITE_URL } from "@/lib/site";

export const dynamic = "force-dynamic";

function escapeXml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;");
}

export async function GET() {
  const pageCount = await getSitemapPageCount();
  const sitemapUrls = [
    `${SITE_URL}/sitemap.xml`,
    ...Array.from(
      { length: pageCount - 1 },
      (_, index) => `${SITE_URL}/sitemaps/${index + 1}.xml`,
    ),
  ];
  const sitemapEntries = sitemapUrls.map((url) => [
    "  <sitemap>",
    `    <loc>${escapeXml(url)}</loc>`,
    "  </sitemap>",
  ].join("\n"));
  const xml = [
    '<?xml version="1.0" encoding="UTF-8"?>',
    '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ...sitemapEntries,
    "</sitemapindex>",
  ].join("\n");

  return new NextResponse(xml, {
    headers: {
      "Content-Type": "application/xml; charset=utf-8",
      "Cache-Control": "public, max-age=0, s-maxage=3600, stale-while-revalidate=86400",
    },
  });
}
