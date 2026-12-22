"use client";
import { Suspense } from "react";
import { useSearchParams } from "next/navigation";
import { getArticles, type Article } from "@/lib/api/news";
import { mergeBy } from "@/lib/feed";
import ArticleCard from "@/app/components/ArticleCard";
import Feed from "@/app/components/Feed";

const merge = mergeBy<Article>(article => article.published_at);

function News() {
  const cursor = useSearchParams().get("cursor");
  return <Feed path="/news" params={{ get: name => name === "cursor" ? cursor : null }} fetchPage={getArticles} merge={merge}
    empty="No news yet. Articles appear when the news worker is running.">
    {articles => <div className="space-y-4">{articles.map(article => <ArticleCard key={article.id} article={article} />)}</div>}
  </Feed>;
}

export default function NewsPage() {
  return <main className="mx-auto w-full max-w-4xl space-y-5 p-6">
    <h1 className="text-3xl font-bold">News</h1>
    <Suspense fallback={<p role="status">Loading…</p>}><News /></Suspense>
  </main>;
}
