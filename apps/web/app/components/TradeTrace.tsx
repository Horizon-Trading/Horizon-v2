import { describeSkip, type SignalTrade } from "@/lib/trade";

const time = (value: string) => value.replace("T", " ").slice(0, 19);

export default function TradeTrace({ trade }: { trade: SignalTrade }) {
  return <section className="space-y-3"><h2 className="text-xl font-semibold">Paper trade</h2>
    {trade.state === "skipped" && trade.skip && <p>Skipped. {describeSkip(trade.skip.reason)} <span className="text-sm">Decided {time(trade.skip.decided_at)} UTC.</span></p>}
    {trade.state === "not_evaluated" && <p>No decision recorded. The signal is new, or the trader was not running when it was created.</p>}
    {trade.orders.map(order => <div key={order.id} className="space-y-2 rounded border border-gray-300 p-4">
      <h3 className="font-semibold">{order.side === "buy" ? "Buy" : "Sell"} {order.quantity} {order.ticker}: {order.status.replaceAll("_", " ")}</h3>
      <p className="text-sm">Filled {order.filled_quantity} of {order.quantity}. Fee: {order.fee === null ? "not recorded" : order.fee.toLocaleString(undefined, { style: "currency", currency: "USD" }) + (order.fee_source === "modeled" ? " (assumed)" : "")}. {order.error && "Last error: " + order.error + "."}</p>
      <ol className="list-inside list-disc text-sm">
        {order.events.map((event, index) => <li key={"event" + index}>{time(event.occurred_at)} UTC: {event.status.replaceAll("_", " ")}, {event.filled_quantity} filled</li>)}
        {order.executions.map((fill, index) => <li key={"fill" + index}>{time(fill.observed_at)} UTC: {fill.quantity} at {fill.price.toLocaleString(undefined, { style: "currency", currency: "USD" })}</li>)}
      </ol>
      {order.events.length === 0 && <p className="text-sm">Status changes were not recorded for this order.</p>}
    </div>)}
  </section>;
}
