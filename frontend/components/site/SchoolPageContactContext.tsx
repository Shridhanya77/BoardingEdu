"use client";

import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type Dispatch,
  type ReactNode,
  type SetStateAction,
} from "react";

export type SchoolPageContactMarker = {
  categoryKey: string | null;
  pathname: string;
};

type SchoolPageContactContextValue = {
  marker: SchoolPageContactMarker | null;
  setMarker: Dispatch<SetStateAction<SchoolPageContactMarker | null>>;
  clearMarker: (pathname: string) => void;
};

const SchoolPageContactContext = createContext<SchoolPageContactContextValue | null>(null);

export function SchoolPageContactProvider({ children }: { children: ReactNode }) {
  const [marker, setMarker] = useState<SchoolPageContactMarker | null>(null);
  const clearMarker = useCallback((pathname: string) => {
    setMarker((current) => current?.pathname === pathname ? null : current);
  }, []);
  const value = useMemo(
    () => ({ marker, setMarker, clearMarker }),
    [marker, clearMarker],
  );

  return (
    <SchoolPageContactContext.Provider value={value}>
      {children}
    </SchoolPageContactContext.Provider>
  );
}

export function useSchoolPageContact() {
  const context = useContext(SchoolPageContactContext);
  if (!context) {
    throw new Error("useSchoolPageContact must be used within SchoolPageContactProvider.");
  }
  return context;
}
