"use client";

import { useEffect, useRef } from "react";
import { useAuth } from "@/lib/auth";
import { dashboards, schools } from "@/lib/api";
import { readRecentSchoolIds, saveRecentSchoolIds } from "@/lib/recent-schools";
import { announceSchoolViewRecorded } from "@/lib/school-view-count";

export default function RecentSchoolTracker({ schoolId }: { schoolId: string }) {
  const { status, user } = useAuth();
  const trackedSchoolId = useRef<string | null>(null);

  useEffect(() => {
    try {
      saveRecentSchoolIds([schoolId, ...readRecentSchoolIds()]);
    } catch (reason) {
      console.error("Could not save this school to recently viewed history.", reason);
    }
  }, [schoolId]);

  useEffect(() => {
    if (status !== "authenticated" && status !== "guest") return;
    if (trackedSchoolId.current !== schoolId) {
      trackedSchoolId.current = schoolId;
      schools
        .trackEngagement(schoolId, "SCHOOL_VIEW")
        .then(({ recorded }) => {
          if (recorded) announceSchoolViewRecorded(schoolId);
        })
        .catch((reason: unknown) => {
          console.error("Could not record this school view.", reason);
        });
    }
    if (status === "authenticated" && user?.role === "PARENT") {
      dashboards.trackRecentlyViewedSchool(schoolId).catch((reason: unknown) => {
        console.error("Could not sync recently viewed school history.", reason);
      });
    }
  }, [schoolId, status, user?.role]);

  return null;
}
