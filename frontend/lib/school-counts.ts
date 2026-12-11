import type { SchoolListItem } from "@/lib/api";
import { formatCompactNumber } from "./number-format";

const countFormatter = new Intl.NumberFormat("en-IN");

type SchoolCountValues = Pick<
  SchoolListItem,
  | "actual_review_count"
  | "display_review_count"
  | "review_count_admin_managed"
  | "actual_view_count"
  | "display_view_count"
  | "view_count_admin_managed"
>;

type ReviewSummaryCountValues = {
  review_count: number;
  actual_review_count?: number;
  display_review_count?: number;
  review_count_admin_managed?: boolean;
};

export function reviewSummaryCountLabels(summary: ReviewSummaryCountValues) {
  const actualReviewCount = summary.actual_review_count ?? summary.review_count;
  const reviewCountAdminManaged = summary.review_count_admin_managed === true;
  const displayReviewCount = reviewCountAdminManaged
    ? summary.display_review_count ?? actualReviewCount
    : actualReviewCount;

  return {
    actualReviewCount,
    displayReviewCount,
    reviewCountAdminManaged,
    actualLabel: actualReviewCount
      ? `${countFormatter.format(actualReviewCount)} published review${actualReviewCount === 1 ? "" : "s"}`
      : "No published reviews yet",
    displayLabel: `Admin-managed display count: ${countFormatter.format(displayReviewCount)} review${displayReviewCount === 1 ? "" : "s"}`,
  };
}

export function reviewCountDisplayText(school: SchoolCountValues) {
  const count = school.review_count_admin_managed
    ? school.display_review_count
    : school.actual_review_count;
  return countFormatter.format(count);
}

export function viewCountDisplayText(school: SchoolCountValues) {
  const count = school.view_count_admin_managed
    ? school.display_view_count
    : school.actual_view_count;
  return formatCompactNumber(count);
}
