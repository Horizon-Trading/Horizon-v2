import type { Metadata } from "next";
import "./globals.css";
import SiteHeader from "./components/SiteHeader";
import Usage from "./components/Usage";
import { siteUrl } from "@/lib/site";

const title = "Horizon: market news with the evidence behind it", base = siteUrl();
const description = "Scores market news for the stocks you follow and shows how similar signals turned out. Paper trading only.";

export const metadata: Metadata = {
  title, description,
  // "./" is the address of the page being shown, without filters.
  ...(base && { metadataBase: base, alternates: { canonical: "./" } }),
  openGraph: { title, description, siteName: "Horizon", type: "website", ...(base && { url: "./" }) },
  twitter: { card: "summary_large_image" },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className="h-full antialiased"
    >
      <body className="min-h-full flex flex-col"><SiteHeader /><Usage /><div id="content" tabIndex={-1} className="outline-none">{children}</div></body>
    </html>
  );
}
