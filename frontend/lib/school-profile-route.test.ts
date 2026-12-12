import { afterEach, describe, expect, it } from "vitest";

import {
  configureSchoolDetailUrlPattern,
  DEFAULT_SCHOOL_DETAIL_URL_PATTERN,
  schoolProfilePathFromSlugs,
} from "@/lib/seo-slugs";
import {
  schoolFirstProfileGeo,
  schoolSlugFromProfileSegments,
} from "@/lib/school-profile-route";

describe("school profile route patterns", () => {
  afterEach(() => configureSchoolDetailUrlPattern(DEFAULT_SCHOOL_DETAIL_URL_PATTERN));

  it("extracts a school slug and geography from the school-first path", () => {
    const segments = ["green-valley-school", "pune", "maharashtra", "india"];
    expect(schoolSlugFromProfileSegments(segments)).toBe("green-valley-school");
    expect(schoolFirstProfileGeo(segments)).toEqual({
      localitySlug: null,
      citySlug: "pune",
      stateSlug: "maharashtra",
      countrySlug: "india",
    });
  });

  it("continues recognizing the previous country-first path", () => {
    const segments = ["india", "maharashtra", "pune", "green-valley-school"];
    expect(schoolSlugFromProfileSegments(segments)).toBe("green-valley-school");
    expect(schoolFirstProfileGeo(segments)).toBeNull();
  });

  it("generates and resolves the configured path for schools outside India", () => {
    configureSchoolDetailUrlPattern("/{country}/{state}/{city}/{slug}/");
    const path = schoolProfilePathFromSlugs({
      countrySlug: "Canada",
      stateSlug: "Ontario",
      citySlug: "Toronto",
      schoolSlug: "Green Valley School",
    });
    const segments = path.split("/").filter(Boolean);

    expect(path).toBe("/canada/ontario/toronto/green-valley-school/");
    expect(schoolSlugFromProfileSegments(segments)).toBe("green-valley-school");
    expect(schoolFirstProfileGeo(segments)).toEqual({
      localitySlug: null,
      citySlug: "toronto",
      stateSlug: "ontario",
      countrySlug: "canada",
    });
  });
});
