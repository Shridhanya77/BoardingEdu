"use client";

import { useEffect, useState } from "react";
import { Eye, Star } from "lucide-react";
import {
  incrementSchoolViewCounts,
  subscribeToSchoolViewRecorded,
} from "@/lib/school-view-count";

type Props = {
  schoolId: string;
  actualViewCount: number;
  displayViewCount: number;
  viewCountAdminManaged: boolean;
  actualReviewCount: number;
  displayReviewCount: number;
  reviewCountAdminManaged: boolean;
};

export default function SchoolProfileHeroCounts({
  schoolId,
  actualViewCount,
  displayViewCount,
  viewCountAdminManaged,
  actualReviewCount,
  displayReviewCount,
  reviewCountAdminManaged,
}: Props) {
  const [views, setViews] = useState({
    actual: actualViewCount,
    displayed: displayViewCount,
    adminManaged: viewCountAdminManaged,
  });

  useEffect(() => {
    setViews({
      actual: actualViewCount,
      displayed: displayViewCount,
      adminManaged: viewCountAdminManaged,
    });
  }, [actualViewCount, displayViewCount, viewCountAdminManaged]);

  useEffect(
    () =>
      subscribeToSchoolViewRecorded(schoolId, () => {
        setViews((current) => incrementSchoolViewCounts(current));
      }),
    [schoolId],
  );

  return (
    <>
      <span className="school-chip school-chip--count">
        <Eye size={14} aria-hidden="true" />
        <span className="school-chip__count-content">
          <strong>
            {views.adminManaged
              ? `Admin-managed views: ${views.displayed.toLocaleString("en-IN")}`
              : `${views.actual.toLocaleString("en-IN")} views`}
          </strong>
          {views.adminManaged && (
            <small>Actual recorded views: {views.actual.toLocaleString("en-IN")}</small>
          )}
        </span>
      </span>
      <span className="school-chip school-chip--count">
        <Star size={14} aria-hidden="true" />
        <span className="school-chip__count-content">
          <strong>
            {reviewCountAdminManaged
              ? `Admin-managed reviews: ${displayReviewCount.toLocaleString("en-IN")}`
              : `${actualReviewCount.toLocaleString("en-IN")} published reviews`}
          </strong>
          {reviewCountAdminManaged && (
            <small>Actual approved reviews: {actualReviewCount.toLocaleString("en-IN")}</small>
          )}
        </span>
      </span>
    </>
  );
}
