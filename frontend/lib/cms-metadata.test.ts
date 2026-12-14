import { describe, expect, it } from "vitest";

import type { WebsiteConfiguration } from "@/lib/api";
import { schoolListingSEOForPath } from "@/lib/cms-metadata";

describe("schoolListingSEOForPath", () => {
  const config = {
    settings: {},
    branding: {},
    footer: {},
    header: null,
    footer_menu: null,
    announcements: [],
    banners: [],
    texts: [],
    categories: [],
    social_links: [],
    url_templates: [],
    seo: {
      items: [
        {
          path: "/best-boys-boarding-schools-2026-27/",
          listing_category: "BOARDING_SCHOOLS",
          listing_board: "board-id",
          listing_gender: "BOYS",
          listing_academic_year_code: "2026-27",
          listing_ordering: "-review_count",
        },
        { path: "/about/", title: "About BoardingEdu" },
      ],
    },
    redirects: [],
  } satisfies WebsiteConfiguration;

  it("finds custom listing filters using normalized paths", () => {
    expect(
      schoolListingSEOForPath(config, "best-boys-boarding-schools-2026-27"),
    ).toMatchObject({
      listing_category: "BOARDING_SCHOOLS",
      listing_board: "board-id",
      listing_gender: "BOYS",
      listing_academic_year_code: "2026-27",
      listing_ordering: "-review_count",
    });
  });

  it("does not treat ordinary SEO records as school listings", () => {
    expect(schoolListingSEOForPath(config, "/about/")).toBeNull();
  });
});
