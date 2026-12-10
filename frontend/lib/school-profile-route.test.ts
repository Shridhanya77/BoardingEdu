import { afterEach, describe, expect, it } from "vitest";

import {
  configureSchoolDetailUrlPattern,
  DEFAULT_SCHOOL_DETAIL_URL_PATTERN,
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
});
