"use client";

import { useEffect, useState } from "react";
import { website, type WebsiteConfiguration } from "@/lib/api";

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

export function textValue(config: WebsiteConfiguration | null, key: string) {
  const match = config?.texts?.find((item) => item.key === key && item.status === "PUBLISHED");
  return match?.value || "";
}

export function cmsText(config: WebsiteConfiguration | null, key: string, fallback: string) {
  const match = config?.texts?.find((item) => item.key === key && item.status === "PUBLISHED");
  if (match?.value?.trim()) return match.value.trim();
  if (match?.default_value?.trim()) return match.default_value.trim();
  const value = textValue(config, key).trim();
  return value || fallback;
}

export function cmsColor(config: WebsiteConfiguration | null, key: string, fallback: string) {
  const match = config?.texts?.find((item) => item.key === key && item.status === "PUBLISHED");
  const raw = match?.value?.trim() || match?.default_value?.trim() || "";
  if (raw && /^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$/.test(raw)) return raw;
  return fallback;
}

export function publishedSection(
  page: { sections: Array<{ section_type: string; enabled: boolean; status: string }> } | null,
  type: string,
) {
  if (!page) return true;
  return page.sections.some((section) => (
    section.section_type === type && section.enabled && section.status === "PUBLISHED"
  ));
}
