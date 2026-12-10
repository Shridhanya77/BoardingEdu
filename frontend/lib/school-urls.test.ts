import { describe, expect, it } from "vitest";

import { boardFilteredListingPath } from "@/lib/school-urls";

describe("boardFilteredListingPath", () => {
  it("adds a board filter without dropping a place and category path", () => {
    expect(
      boardFilteredListingPath(
        "/india/maharashtra/pune/boarding-schools/",
        "CAMBRIDGE",
      ),
    ).toBe("/india/maharashtra/pune/boarding-schools/?board=cambridge");
  });
});
