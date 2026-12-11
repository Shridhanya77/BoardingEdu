import { describe, expect, it } from "vitest";
import {
  reviewCountDisplayText,
  reviewSummaryCountLabels,
  viewCountDisplayText,
} from "./school-counts";

const counts = {
  actual_review_count: 12,
  display_review_count: 18,
  review_count_admin_managed: false,
  actual_view_count: 20_001,
  display_view_count: 20_001,
  view_count_admin_managed: false,
};

describe("school count display text", () => {
  it("keeps review totals exact and compacts public view totals", () => {
    expect(reviewCountDisplayText(counts)).toBe("12");
    expect(viewCountDisplayText(counts)).toBe("20K");
  });

  it("shows only the configured display values when overrides are enabled", () => {
    expect(
      reviewCountDisplayText({
        ...counts,
        review_count_admin_managed: true,
      }),
    ).toBe("18");
    expect(
      viewCountDisplayText({
        ...counts,
        view_count_admin_managed: true,
        display_view_count: 25_000,
      }),
    ).toBe("25K");
  });

  it("labels the admin-managed review display count separately from actual reviews", () => {
    expect(
      reviewSummaryCountLabels({
        review_count: 3,
        actual_review_count: 3,
        display_review_count: 42,
        review_count_admin_managed: true,
      }),
    ).toEqual({
      actualReviewCount: 3,
      displayReviewCount: 42,
      reviewCountAdminManaged: true,
      actualLabel: "3 published reviews",
      displayLabel: "Admin-managed display count: 42 reviews",
    });
  });

  it("keeps smaller view counts readable and compacts at the thousand threshold", () => {
    expect(viewCountDisplayText({ ...counts, actual_view_count: 999 })).toBe("999");
    expect(viewCountDisplayText({ ...counts, actual_view_count: 1_000 })).toBe("1K");
  });
});
