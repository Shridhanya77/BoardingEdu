"use client";

import Link from "next/link";
import { useWebsiteConfig } from "@/lib/website-config";

type BannerPlacement = "HOME" | "LISTING" | "CITY" | "STATE" | "DETAIL";

export default function HomepageBanners({ placement = "HOME" }: { placement?: BannerPlacement }) {
  const config = useWebsiteConfig();
  const banners = [...(config?.banners || [])]
    .filter((banner) => banner.placement === placement)
    .sort((left, right) => left.display_order - right.display_order);
  if (!banners.length) return null;

  return (
    <div className="cms-banner-rail">
      {banners.map((banner) => {
        const image = banner.desktop_image || banner.background_image || "";
        return (
          <article className="cms-banner" key={banner.banner_id}>
            {image ? (
              <picture>
                {banner.mobile_image ? <source media="(max-width: 700px)" srcSet={banner.mobile_image} /> : null}
                <img src={image} alt={banner.alt_text || banner.heading || banner.name} />
              </picture>
            ) : null}
            <div>
              {banner.heading ? <h2>{banner.heading}</h2> : null}
              {banner.subheading ? <p className="cms-banner__sub">{banner.subheading}</p> : null}
              {banner.description ? <p>{banner.description}</p> : null}
              <div className="cms-banner__actions">
                {banner.cta_text && banner.cta_url ? <Link href={banner.cta_url}>{banner.cta_text}</Link> : null}
                {banner.secondary_cta_text && banner.secondary_cta_url ? (
                  <Link href={banner.secondary_cta_url}>{banner.secondary_cta_text}</Link>
                ) : null}
              </div>
            </div>
          </article>
        );
      })}
    </div>
  );
}
