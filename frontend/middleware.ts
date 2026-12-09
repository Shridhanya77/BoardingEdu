import { NextResponse, type NextRequest } from "next/server";

const configuredApiBase = process.env.NEXT_PUBLIC_API_BASE;
const API_BASE = (
  !configuredApiBase || configuredApiBase.includes("railway.app")
    ? "https://boardingedu-backend.onrender.com/api"
    : configuredApiBase
).replace(/\/+$/, "");

type RedirectRule = {
  source_path?: string;
  destination_path?: string;
  status_code?: number;
  enabled?: boolean;
};

let cachedRedirects: { at: number; rules: RedirectRule[] } | null = null;

async function loadRedirects() {
  if (cachedRedirects && Date.now() - cachedRedirects.at < 60_000) return cachedRedirects.rules;
  const response = await fetch(`${API_BASE}/website/public/redirects/`, { cache: "no-store" });
  if (!response.ok) return cachedRedirects?.rules ?? [];
  const rules = await response.json() as RedirectRule[];
  cachedRedirects = { at: Date.now(), rules: Array.isArray(rules) ? rules : [] };
  return cachedRedirects.rules;
}

export async function middleware(request: NextRequest) {
  const pathname = request.nextUrl.pathname;
  if (pathname.startsWith("/backend-api") || pathname.startsWith("/api")) {
    return NextResponse.next();
  }

  try {
    const redirects = await loadRedirects();
    const normalized = pathname.endsWith("/") ? pathname : `${pathname}/`;
    const match = redirects.find((rule) => {
      if (!rule.enabled || !rule.source_path || !rule.destination_path) return false;
      const source = rule.source_path.endsWith("/") ? rule.source_path : `${rule.source_path}/`;
      return source === normalized || rule.source_path === pathname;
    });
    if (!match?.destination_path || match.destination_path === pathname) return NextResponse.next();
    const destination = match.destination_path.startsWith("http")
      ? match.destination_path
      : new URL(match.destination_path, request.url);
    const status = match.status_code === 302 ? 302 : 301;
    return NextResponse.redirect(destination, status);
  } catch {
    return NextResponse.next();
  }
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\..*).*)"],
};
