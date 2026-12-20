import type { SampleTrade } from "@/lib/api/sample";
const money = (value: number) => value.toLocaleString(undefined, { style: "currency", currency: "USD" });
const day = (value: string) => new Date(value).toLocaleDateString();

export default function SampleOutcome({ trade }: { trade: SampleTrade | undefined }) {
  if (!trade) return <p className="text-sm">No simulated trade: the model&rsquo;s direction was &ldquo;watch&rdquo;, so this signal was skipped.</p>;
  return <p className="text-sm">Simulated trade: bought {trade.quantity} {trade.ticker} at {money(trade.avg_entry_price)} on {day(trade.opened_at)} and
    sold at {money(trade.avg_exit_price)} on {day(trade.closed_at)}. Result: {money(trade.realized_pnl)} before fees and {money(trade.net_pnl)} after {money(trade.fees)} in assumed fees.</p>;
}
