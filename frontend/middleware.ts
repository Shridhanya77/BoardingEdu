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

type PublicRouteConfig = {
  url_templates?: Array<{ key: string; pattern: string; applicable: boolean }>;
  categories?: Array<{ category_key: string; listing_slug?: string }>;
};

let cachedRedirects: { at: number; rules: RedirectRule[] } | null = null;
let cachedRouteConfig: { at: number; config: PublicRouteConfig } | null = null;

function escapeRegex(value: string) {
  return value.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function matchPattern(pattern: string, pathname: string) {
  const source = pattern.endsWith("/") ? pattern : `${pattern}/`;
  const tokens = Array.from(source.matchAll(/\{([a-z][a-z0-9_]*)\}/g));
  let expression = "";
  let cursor = 0;
  for (const token of tokens) {
    const index = token.index ?? 0;
    expression += escapeRegex(source.slice(cursor, index)) + "([^/]+)";
    cursor = index + token[0].length;
  }
  expression += escapeRegex(source.slice(cursor));
  const match = new RegExp(`^${expression}$`).exec(pathname);
  if (!match) return null;

  const values: Record<string, string> = {};
  tokens.forEach((token, index) => {
    values[token[1]!] = match[index + 1]!;
  });
  return values;
}

export function resolveRedirect(rule: RedirectRule, pathname: string) {
  if (!rule.enabled || !rule.source_path || !rule.destination_path) return null;
  const values = matchPattern(rule.source_path, pathname);
  if (!values) return null;
  const destinationPath = rule.destination_path.replace(
    /\{([a-z][a-z0-9_]*)\}/g,
    (_placeholder, name: string) => values[name] ?? "",
  );
  if (/\{[a-z][a-z0-9_]*\}/.test(destinationPath) || !destinationPath) return null;
  return destinationPath;
}

async function loadRouteConfig(): Promise<PublicRouteConfig | null> {
  if (cachedRouteConfig && Date.now() - cachedRouteConfig.at < 60_000) {
    return cachedRouteConfig.config;
  }
  const response = await fetch(`${API_BASE}/website/public/config/`, { cache: "no-store" });
  if (!response.ok) return cachedRouteConfig?.config ?? null;
  const config = await response.json() as PublicRouteConfig;
  cachedRouteConfig = { at: Date.now(), config };
  return config;
}

function configuredHandlerPath(
  key: string,
  params: Record<string, string>,
  config: PublicRouteConfig,
) {
  const categorySlug = (categoryKey: string, fallback: string) =>
    config.categories?.find((category) => category.category_key === categoryKey)?.listing_slug || fallback;

  const handlerPatterns: Record<string, string> = {
    homepage: "/",
    school_directory: "/schools/",
    boarding_listing: `/schools/${categorySlug("BOARDING_SCHOOLS", "boarding-schools")}/`,
    day_listing: `/schools/${categorySlug("DAY_SCHOOLS", "day-schools")}/`,
    state_page: "/{country}/{state}/",
    city_page: params.locality
      ? "/{country}/{state}/{city}/{locality}/"
      : "/{country}/{state}/{city}/",
    blog_listing: "/blogs/",
    blog_detail: "/blogs/{slug}/",
    about: "/about/",
    contact: "/contact/",
    counselling: "/counselling/",
    compare: "/compare/",
    reviews: "/reviews/",
    fee_calculator: "/fee-calculator/",
    engineering_listing: "/colleges/engineering/",
    management_listing: "/colleges/management/",
    guides: "/guides/",
    grievance: "/grievance/",
    cookies: "/cookies/",
  };
  const target = handlerPatterns[key];
  if (!target) return null;
  const unresolved = Array.from(target.matchAll(/\{([a-z][a-z0-9_]*)\}/g))
    .some((token) => !params[token[1]!]);
  if (unresolved) return null;
  return target.replace(
    /\{([a-z][a-z0-9_]*)\}/g,
    (_placeholder, name: string) => params[name] ?? "",
  );
}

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
    const match = redirects
      .map((rule) => ({ rule, destinationPath: resolveRedirect(rule, normalized) }))
      .find((entry) => Boolean(entry.destinationPath));
    if (match?.destinationPath) {
      const destination = match.destinationPath.startsWith("http")
        ? new URL(match.destinationPath)
        : new URL(match.destinationPath, request.url);
      if (destination.href !== request.nextUrl.href) {
        const status = match.rule.status_code === 302 ? 302 : 301;
        return NextResponse.redirect(destination, status);
      }
    }
  } catch {
    // Redirect configuration is optional at runtime; continue to configured routes.
  }

  try {
    const routeConfig = await loadRouteConfig();
    for (const template of routeConfig?.url_templates ?? []) {
      if (!template.applicable || !template.pattern) continue;
      const params = matchPattern(template.pattern, normalizedPath(pathname));
      if (!params) continue;
      const target = configuredHandlerPath(template.key, params, routeConfig!);
      if (target && target !== pathname) {
        return NextResponse.rewrite(new URL(target, request.url));
      }
    }
  } catch {
    return NextResponse.next();
  }
  return NextResponse.next();
}

function normalizedPath(pathname: string) {
  return pathname.endsWith("/") ? pathname : `${pathname}/`;
}

export const config = {
  matcher: ["/((?!_next/static|_next/image|favicon.ico|.*\\..*).*)"],
};
