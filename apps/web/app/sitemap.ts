import type { MetadataRoute } from "next";
import { LISTED_PAGES, siteUrl } from "@/lib/site";

export default function sitemap(): MetadataRoute.Sitemap {
  const base = siteUrl();
  return base ? LISTED_PAGES.map(path => ({ url: new URL(path, base).href })) : [];
}
