import type { SchoolListItem } from "@/lib/api";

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

export function reviewCountDisplayText(school: SchoolCountValues) {
  if (school.review_count_admin_managed) {
    return `Admin-managed display count: ${countFormatter.format(school.display_review_count)}; actual approved reviews: ${countFormatter.format(school.actual_review_count)}`;
  }
  const count = school.actual_review_count;
  return `${countFormatter.format(count)} published review${count === 1 ? "" : "s"}`;
}

export function viewCountDisplayText(school: SchoolCountValues) {
  if (school.view_count_admin_managed) {
    return `Admin-managed display count: ${countFormatter.format(school.display_view_count)}; actual recorded views: ${countFormatter.format(school.actual_view_count)}`;
  }
  return `${countFormatter.format(school.actual_view_count)} views`;
}
