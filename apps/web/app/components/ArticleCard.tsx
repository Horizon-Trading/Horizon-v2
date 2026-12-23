import Link from "next/link";
import type { Article } from "@/lib/api/news";
import NewsCard from "./NewsCard";

const LINK = "inline-flex min-h-11 items-center text-blue-600 underline dark:text-blue-400";

// An article once, with a link to the signal history of each symbol it affects.
export default function ArticleCard({ article, listPath = "/signals" }: { article: Article; listPath?: string }) {
  return <NewsCard news={article}>
    {article.tickers.length === 0 ? <p className="text-sm">No symbol is linked to this article.</p>
      : <ul className="flex flex-wrap gap-x-6 text-sm">{article.tickers.map(({ ticker, signal_id }) => <li key={ticker}>
          <Link className={LINK} href={listPath + "?ticker=" + encodeURIComponent(ticker)}>{ticker} signals</Link>{signal_id === null && " (none for this article yet)"}</li>)}</ul>}
  </NewsCard>;
}
