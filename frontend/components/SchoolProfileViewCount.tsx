"use client";

import { useEffect, useState } from "react";
import { Eye } from "lucide-react";
import {
  incrementSchoolViewCounts,
  subscribeToSchoolViewRecorded,
} from "@/lib/school-view-count";

type Props = {
  schoolId: string;
  actualViewCount: number;
  displayViewCount: number;
  viewCountAdminManaged: boolean;
};

export default function SchoolProfileViewCount({
  schoolId,
  actualViewCount,
  displayViewCount,
  viewCountAdminManaged,
}: Props) {
  const [counts, setCounts] = useState({
    actual: actualViewCount,
    displayed: displayViewCount,
    adminManaged: viewCountAdminManaged,
  });

  useEffect(() => {
    setCounts({
      actual: actualViewCount,
      displayed: displayViewCount,
      adminManaged: viewCountAdminManaged,
    });
  }, [actualViewCount, displayViewCount, viewCountAdminManaged]);

  useEffect(
    () =>
      subscribeToSchoolViewRecorded(schoolId, () => {
        setCounts((current) => incrementSchoolViewCounts(current));
      }),
    [schoolId],
  );

  return (
    <div className="school-quick-stat">
      <dt>
        <span className="school-quick-stat__icon">
          <Eye size={16} aria-hidden="true" />
        </span>
        {counts.adminManaged ? "Admin-managed view display count" : "Verified views"}
      </dt>
      <dd>
        {counts.displayed.toLocaleString("en-IN")}
        {counts.adminManaged && (
          <small>
            Actual recorded views: {counts.actual.toLocaleString("en-IN")}. This is an
            admin-managed display figure.
          </small>
        )}
      </dd>
    </div>
  );
}
