import { describe, expect, it } from "vitest";
import { incrementSchoolViewCounts } from "./school-view-count";

describe("incrementSchoolViewCounts", () => {
  it("increments actual and displayed counts when there is no override", () => {
    expect(
      incrementSchoolViewCounts({
        actual: 20_000,
        displayed: 20_000,
        adminManaged: false,
      }),
    ).toEqual({
      actual: 20_001,
      displayed: 20_001,
      adminManaged: false,
    });
  });

  it("increments actual views without changing an admin-managed display value", () => {
    expect(
      incrementSchoolViewCounts({
        actual: 20_000,
        displayed: 25_000,
        adminManaged: true,
      }),
    ).toEqual({
      actual: 20_001,
      displayed: 25_000,
      adminManaged: true,
    });
  });
});
