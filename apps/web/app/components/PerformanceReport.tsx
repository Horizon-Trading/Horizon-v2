import Link from "next/link";
import TimeChart from "./TimeChart";
import type { PerformanceView } from "@/lib/api/performance";
import { day, describeAccountGaps, describeCoverage, signedPercent } from "@/lib/performance";

const money = (value: number | null) => value === null ? "Unavailable" : value.toLocaleString("en-US", { style: "currency", currency: "USD" });
const share = (value: number | null) => value === null ? "Unavailable" : (value * 100).toFixed(1) + "%";
const points = (value: number) => signedPercent(value / 100, 1);
const OUTCOME = { pending: "Pending", measured: "Measured", missing_price: "No price" };

function Facts({ items }: { items: [string, string | number][] }) {
  return <dl className="grid grid-cols-2 gap-4 rounded border border-gray-300 p-4 sm:grid-cols-3">
    {items.map(([name, value]) => <div key={name}><dt className="text-sm">{name}</dt><dd className="font-semibold">{value}</dd></div>)}
  </dl>;
}

// `simulated` marks invented data; otherwise these are recorded paper results.
export default function PerformanceReport({ view, simulated, signalPath }: { view: PerformanceView; simulated: boolean; signalPath: string }) {
  const { report: { filters, account, benchmark, trades, signals, as_of }, trades: tradeRows, signals: signalRows } = view;
  const compared = benchmark.status !== "unavailable";
  const recorded = account.series;
  const valued = recorded.filter(point => point.index !== null);
  const accountName = simulated ? "Sample account" : "Paper account";
  return <div className="space-y-8">
    <p className="text-sm">Showing {day(filters.from)} to {day(filters.to)}, {filters.version ? "strategy version " + filters.version : "all strategy versions"}.
      {" "}Calculated {new Date(as_of).toLocaleString()}. <a className="text-blue-600 underline" href="#method">How this is measured, and its limits</a></p>

    <section className="space-y-4"><h2 className="text-xl font-semibold">Account</h2>
      {filters.version && <p className="text-sm">Account value covers every strategy version: they share one account. The version applies to trades and signals only.</p>}
      <Facts items={[
        ["Start date", account.start_date ? day(account.start_date) : "No records"], ["Recorded days", account.days],
        ["Account last recorded", account.last_recorded_at ? new Date(account.last_recorded_at).toLocaleString() : "Never"],
        ["Return", signedPercent(account.total_return)], ["Trading result", money(account.trading_pnl)],
        ["Maximum drawdown", share(account.max_drawdown)], ["Deposits minus withdrawals", money(account.net_flow)],
        ["Value on last day", money(valued.at(-1)?.value ?? null)],
      ]} />
      <p className="text-sm">{describeAccountGaps(account)}</p>
      {compared
        ? <TimeChart title={accountName + " and " + benchmark.symbol + ", change since " + day(benchmark.series[0].date)} dates={benchmark.series.map(row => row.date)}
            breaks={benchmark.missing_dates} format={points} series={[
              { name: accountName, color: "var(--chart-1)", values: benchmark.series.map(row => row.account - 100) },
              { name: benchmark.symbol, color: "var(--chart-2)", values: benchmark.series.map(row => row.benchmark - 100) }]} />
        : <TimeChart title={accountName + ", change since the first day"} dates={recorded.map(row => row.date)} format={points}
            series={[{ name: accountName, color: "var(--chart-1)", values: recorded.map(row => row.index === null ? null : row.index - 100) }]} />}
      <p role="note" className={"text-sm" + (benchmark.status === "complete" ? "" : " rounded border border-amber-500 p-3")}>{describeCoverage(benchmark)}
        {compared && " On the matched days the account changed " + signedPercent(benchmark.account_return) + " and " + benchmark.symbol + " " + signedPercent(benchmark.benchmark_return) + ", without dividends."}</p>
      <TimeChart title="Drawdown: how far the account is below its highest value" dates={recorded.map(row => row.date)} format={points}
        series={[{ name: accountName, color: "var(--chart-1)", values: recorded.map(row => row.drawdown === null ? null : -row.drawdown * 100) }]} />
    </section>

    <section className="space-y-4"><h2 className="text-xl font-semibold">Closed trades</h2>
      <p className="text-sm">{simulated ? "Invented trades" : "Paper trades"} closed in this period.</p>
      <Facts items={[
        ["Closed trades", trades.closed_trades], ["Net result", money(trades.net_pnl)], ["Win rate", share(trades.win_rate)],
        ["Profit factor", trades.profit_factor?.toFixed(2) ?? "Unavailable"], ["Before fees", money(trades.gross_pnl)],
        ["Fees counted", trades.net_pnl === null || trades.gross_pnl === null ? "Unavailable" : money(trades.gross_pnl - trades.net_pnl)],
      ]} />
      {trades.trades_without_fees > 0 && <p className="text-sm">{trades.trades_without_fees} trade(s) have no recorded fees, so the net result may be too high.</p>}
      {tradeRows === null ? <p role="alert">The list of trades could not be loaded.</p> : tradeRows.length === 0 ? <p>No trades closed.</p> : <>
        <div className="overflow-x-auto"><table className="w-full min-w-md text-left text-sm tabular-nums"><thead><tr><th>Ticker</th><th>Closed</th><th>Before fees</th><th>Fees</th><th>After fees</th></tr></thead>
          <tbody>{tradeRows.map(row => <tr className="border-t" key={row.entry_order_id}><td className="py-2"><Link className="text-blue-600 underline" prefetch={false} href={signalPath + row.signal_id}>{row.ticker}</Link></td>
            <td>{new Date(row.closed_at).toLocaleDateString()}</td><td>{money(row.realized_pnl)}</td><td>{row.fees_known ? money(row.fees) : "Not recorded"}</td><td>{row.fees_known ? money(row.net_pnl) : "Unknown"}</td></tr>)}</tbody></table></div>
        {tradeRows.length < trades.closed_trades && <p className="text-sm">Showing the latest {tradeRows.length} of {trades.closed_trades}.</p>}</>}
    </section>

    <section className="space-y-4"><h2 className="text-xl font-semibold">Signal outcomes</h2>
      <p className="text-sm">How prices moved after each signal, whether or not it was traded. These are not trading results.</p>
      <Facts items={[
        ["Signals", signals.total], ["Measured", signals.measured], ["Pending", signals.pending], ["No price", signals.missing_price],
        ["Traded", signals.traded], ["Not traded", signals.not_traded],
        ["“Long” that rose", share(signals.long.gain_rate) + " of " + signals.long.measured],
        ["“Long” average move", signedPercent(signals.long.average_return)],
        ["“Watch” average move", signedPercent(signals.watch.average_return) + " of " + signals.watch.measured],
      ]} />
      {signalRows === null ? <p role="alert">The list of signals could not be loaded.</p> : signalRows.length === 0 ? <p>No signals to measure.</p> : <>
        <div className="overflow-x-auto"><table className="w-full min-w-md text-left text-sm tabular-nums"><thead><tr><th>Ticker</th><th>Signal</th><th>Direction</th><th>Traded</th><th>Outcome</th><th>Move</th></tr></thead>
          <tbody>{signalRows.map(row => <tr className="border-t" key={row.signal_id}><td className="py-2"><Link className="text-blue-600 underline" prefetch={false} href={signalPath + row.signal_id}>{row.ticker}</Link></td>
            <td>{new Date(row.available_at).toLocaleDateString()}</td><td>{row.direction}</td><td>{row.traded ? "Yes" : "No"}</td><td>{OUTCOME[row.status]}</td><td>{row.return_fraction === null ? "—" : signedPercent(row.return_fraction)}</td></tr>)}</tbody></table></div>
        {signalRows.length < signals.total && <p className="text-sm">Showing the latest {signalRows.length} of {signals.total}.</p>}</>}
    </section>

    <section id="method" className="space-y-3 text-sm"><h2 className="text-xl font-semibold">How this is measured, and its limits</h2>
      <ul className="list-disc space-y-2 pl-5">
        <li><strong>{simulated ? "Invented data." : "Paper trading."}</strong> {simulated ? "Every price, trade and account value on this page is made up." : "Orders are simulated by the broker. No real money is used, and real fills could be worse."}</li>
        <li><strong>Account:</strong> cash plus holdings at the last record of each New York day, minus assumed fees. The first day is the starting point. Deposits and withdrawals do not count as results. Days from before holdings were priced separately use the broker&rsquo;s own total.</li>
        <li><strong>Comparison:</strong> {benchmark.symbol} closing prices in US dollars, without dividends. Only days with both values are compared, and a line breaks where a weekday is missing.</li>
        <li><strong>Costs:</strong> fill prices include the bid-ask spread. Slippage from delay, market impact, regulatory fees and dividends are not simulated. Fees are an assumption, not a broker charge.</li>
        <li><strong>Trades:</strong> only fully closed trades count. A breakeven trade counts as a trade but not as a win. Profit factor is total gains divided by total losses.</li>
        <li><strong>Signals:</strong> the move from the first opening price after the signal to the close of the fifth session, without costs. Pending signals and missing prices are never counted as losses. Signals from recovered news, or from before versions were recorded, are left out.</li>
        <li><strong>Small samples:</strong> a few trades or signals say little about future results. Nothing here is a forecast or investment advice.</li>
      </ul>
    </section>
  </div>;
}
