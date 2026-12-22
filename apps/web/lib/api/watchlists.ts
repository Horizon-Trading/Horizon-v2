import { getJson, sendJson } from "./client";

export type Watchlist = { id: string; name: string; tickers: string[] };
const path = (id: string, ticker?: string) => "/account/watchlists/" + encodeURIComponent(id) + (ticker === undefined ? "" : "/tickers/" + encodeURIComponent(ticker));

export const getWatchlists = (signal?: AbortSignal) => getJson<Watchlist[]>("/account/watchlists", signal);
export const createWatchlist = (name: string) => sendJson<Watchlist>("POST", "/account/watchlists", { name });
export const renameWatchlist = (id: string, name: string) => sendJson<void>("PUT", path(id), { name });
export const deleteWatchlist = (id: string) => sendJson<void>("DELETE", path(id));
export const addTicker = (id: string, ticker: string) => sendJson<void>("PUT", path(id, ticker));
export const removeTicker = (id: string, ticker: string) => sendJson<void>("DELETE", path(id, ticker));
