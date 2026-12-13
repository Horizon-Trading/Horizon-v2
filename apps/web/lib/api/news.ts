import { getJson } from "./client";
import type { NewsEvent } from "../types/NewsEvent";
export const getNews = (offset = 0, signal?: AbortSignal) => getJson<NewsEvent[]>("/news?limit=20&offset=" + offset, signal);
