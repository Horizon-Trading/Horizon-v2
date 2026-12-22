import type { Metadata } from "next";
import "./globals.css";
import SiteHeader from "./components/SiteHeader";

export const metadata: Metadata = {
  title: "Horizon 2.0",
  description: "News-driven quantitative research and paper trading",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className="h-full antialiased"
    >
      <body className="min-h-full flex flex-col"><SiteHeader /><div id="content" tabIndex={-1} className="outline-none">{children}</div></body>
    </html>
  );
}
