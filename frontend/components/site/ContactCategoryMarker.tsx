"use client";

import { useEffect } from "react";
import { usePathname } from "next/navigation";
import { useSchoolPageContact } from "./SchoolPageContactContext";

export default function ContactCategoryMarker({ categoryKey }: { categoryKey: string | null }) {
  const pathname = usePathname();
  const { setMarker, clearMarker } = useSchoolPageContact();
  useEffect(() => {
    setMarker({ categoryKey, pathname });
    return () => {
      clearMarker(pathname);
    };
  }, [categoryKey, pathname, setMarker, clearMarker]);
  return null;
}
