"use client";

import { useEffect, useState } from "react";
import { website, type WebsiteConfiguration } from "@/lib/api";
import {
  configureSchoolCategoryProfilePatterns,
  configureSchoolDetailUrlPattern,
} from "@/lib/seo-slugs";

export {
  cmsColor,
  cmsStyleVariables,
  cmsText,
  publishedSection,
  schoolDetailUrlPattern,
  textValue,
  websiteCategory,
} from "@/lib/cms-helpers";

let cached: WebsiteConfiguration | null = null;
let cachedAt = 0;
let pending: Promise<WebsiteConfiguration> | null = null;
const TTL_MS = 15000;
const REFRESH_INTERVAL_MS = 30000;

export function loadWebsiteConfig() {
  if (cached && Date.now() - cachedAt < TTL_MS) return Promise.resolve(cached);
  if (!pending) {
    pending = website.publicConfig().then((config) => {
      cached = config;
      cachedAt = Date.now();
      pending = null;
      configureSchoolDetailUrlPattern(
        config.url_templates.find((item) => item.key === "school_detail")?.pattern,
      );
      configureSchoolCategoryProfilePatterns(config.categories);
      return config;
    }).catch((error) => {
      pending = null;
      throw error;
    });
  }
  return pending;
}

export function refreshWebsiteConfig() {
  cachedAt = 0;
  return loadWebsiteConfig();
}

export function useWebsiteConfig() {
  const [config, setConfig] = useState<WebsiteConfiguration | null>(cached);
  useEffect(() => {
    let cancelled = false;
    const update = (request: Promise<WebsiteConfiguration>) => request.then((next) => {
      if (!cancelled) setConfig(next);
    }).catch(() => undefined);
    update(loadWebsiteConfig());

    const refresh = () => {
      if (document.visibilityState === "visible") update(refreshWebsiteConfig());
    };
    const interval = window.setInterval(refresh, REFRESH_INTERVAL_MS);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, []);
  return config;
}

export function useWebsitePage(slug: string, enabled = true) {
  const [page, setPage] = useState<Awaited<ReturnType<typeof website.page>> | null>(null);

  useEffect(() => {
    if (!enabled) {
      setPage(null);
      return;
    }

    let cancelled = false;
    let requestInFlight = false;
    const refresh = () => {
      if (document.visibilityState !== "visible" || requestInFlight) return;
      requestInFlight = true;
      website.page(slug).then((next) => {
        if (!cancelled) setPage(next);
      }).catch(() => undefined).finally(() => {
        requestInFlight = false;
      });
    };
    refresh();
    const interval = window.setInterval(refresh, REFRESH_INTERVAL_MS);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [enabled, slug]);

  return page;
}

export function useWebsiteLegal(slug: string) {
  const [legalDocument, setLegalDocument] = useState<Awaited<ReturnType<typeof website.legal>> | null>(null);

  useEffect(() => {
    let cancelled = false;
    let requestInFlight = false;
    const refresh = () => {
      if (document.visibilityState !== "visible" || requestInFlight) return;
      requestInFlight = true;
      website.legal(slug).then((next) => {
        if (!cancelled) setLegalDocument(next);
      }).catch(() => undefined).finally(() => {
        requestInFlight = false;
      });
    };
    refresh();
    const interval = window.setInterval(refresh, REFRESH_INTERVAL_MS);
    window.addEventListener("focus", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      cancelled = true;
      window.clearInterval(interval);
      window.removeEventListener("focus", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [slug]);

  return legalDocument;
}

