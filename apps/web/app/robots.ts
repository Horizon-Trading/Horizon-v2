import type { MetadataRoute } from "next";
import { siteUrl } from "@/lib/site";

export default function robots(): MetadataRoute.Robots {
  const base = siteUrl();
  return { rules: { userAgent: "*", allow: ["/$", "/sample", "/_next/", "/opengraph-image"], disallow: "/" },
    ...(base && { sitemap: new URL("/sitemap.xml", base).href }) };
}
