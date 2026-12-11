"use client";

import { useEffect, useState } from "react";
import { Eye, Star } from "lucide-react";
import {
  incrementSchoolViewCounts,
  subscribeToSchoolViewRecorded,
} from "@/lib/school-view-count";
import { formatCompactNumber } from "@/lib/number-format";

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
      <span
        className="school-chip school-chip--count"
        aria-label={`${views.adminManaged ? views.displayed : views.actual} views`}
        role="img"
      >
        <Eye size={14} aria-hidden="true" />
        <strong>{formatCompactNumber(views.adminManaged ? views.displayed : views.actual)}</strong>
      </span>
      <span
        className="school-chip school-chip--count"
        aria-label={`${reviewCountAdminManaged ? displayReviewCount : actualReviewCount} reviews`}
        role="img"
      >
        <Star size={14} aria-hidden="true" />
        <strong>
          {(reviewCountAdminManaged ? displayReviewCount : actualReviewCount).toLocaleString("en-IN")}
        </strong>
      </span>
    </>
  );
}
