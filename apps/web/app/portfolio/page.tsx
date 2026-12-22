"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { getPortfolio, getOrders, getTrades, type Portfolio } from "@/lib/api/portfolio";
import { applyResult, emptySection, type Section } from "@/lib/sections";
import LineChart from "@/app/components/LineChart";
import FreshnessNote from "@/app/components/FreshnessNote";
import DegradedBanner from "@/app/components/DegradedBanner";
import { object } from "@/app/components/QuantResults";
import { describeAccountCheck } from "@/lib/account";
import { startPolling } from "@/lib/poller";
import { POLL_INTERVAL_MS } from "@/lib/polling";

const money = (value: number | null | undefined) => value == null ? "Unavailable" : value.toLocaleString(undefined,{style:"currency",currency:"USD"});
const percent = (value: number | null | undefined) => value == null ? "Unavailable" : (value*100).toFixed(2)+"%";

export default function PortfolioPage() {
  const [portfolio,setPortfolio]=useState<Section<Portfolio>>(emptySection);
  const [orderPage,setOrderPage]=useState<Section<Awaited<ReturnType<typeof getOrders>>>>(emptySection);
  const [tradePage,setTradePage]=useState<Section<Awaited<ReturnType<typeof getTrades>>>>(emptySection);
  const [offset,setOffset]=useState(0);
  const [checkedAt,setCheckedAt]=useState(0);
  const [revision,setRevision]=useState(0);
  useEffect(()=>{
    let active=true;
    async function load(signal: AbortSignal) {
      const [portfolioResult,orderResult,tradeResult]=await Promise.allSettled([getPortfolio(signal),getOrders(offset,signal),getTrades(offset,signal)]);
      if(!active) return;
      const now=Date.now();
      setPortfolio(previous=>applyResult(previous,portfolioResult,now));
      setOrderPage(previous=>applyResult(previous,orderResult,now));
      setTradePage(previous=>applyResult(previous,tradeResult,now));
      setCheckedAt(now);
    }
    const stop=startPolling(load,POLL_INTERVAL_MS);
    return ()=>{active=false;stop();};
  },[offset,revision]);
  function navigate(next:number){setOrderPage(emptySection());setTradePage(emptySection());setOffset(next);}
  const data=portfolio.value;
  const orders=orderPage.value??[];
  const trades=tradePage.value??[];
  const failures=[portfolio.error&&"Account: "+portfolio.error,orderPage.error&&"Orders: "+orderPage.error,tradePage.error&&"Trades: "+tradePage.error].filter(Boolean) as string[];
  const snapshot=data?.snapshot;
  const brokerPositions=Array.isArray(snapshot?.broker_positions)?snapshot.broker_positions:[];
  return <main className="mx-auto w-full max-w-6xl space-y-6 p-6">
    <Link href="/" className="text-blue-600 underline">Back to dashboard</Link>
    <h1 className="text-3xl font-bold">Paper portfolio</h1>
    <p><Link href="/performance" className="text-blue-600 underline">Results over time, compared with the market</Link></p>
    <FreshnessNote section={portfolio} now={checkedAt} />
    <DegradedBanner failures={failures} retry={()=>setRevision(revision+1)} />
    {!data && !portfolio.error && <p role="status">Loading portfolio…</p>}
    {data && <>
      <p>Automatic paper submissions: {snapshot?.trading_enabled ? "Enabled" : "Disabled"}. Last recorded account change: {snapshot ? new Date(snapshot.captured_at).toLocaleString() : "Unavailable; start the worker"} (unchanged balances are re-recorded every six hours).</p>
      <dl className="grid gap-5 rounded border border-gray-300 p-5 sm:grid-cols-3">
        <div><dt>Paper equity</dt><dd>{money(snapshot?.equity)}</dd></div>
        <div><dt>Cash</dt><dd>{money(snapshot?.cash)}</dd></div>
        <div><dt>Buying power</dt><dd>{money(snapshot?.buying_power)}</dd></div>
        <div><dt>Broker-reported return (1 month)</dt><dd>{percent(data.performance.total_return)}</dd></div>
        <div><dt>Reported performance drawdown (1 month)</dt><dd>{percent(data.performance.max_drawdown)}</dd></div>
        <div><dt>Horizon closed trades</dt><dd>{data.trades.closed_trades}</dd></div>
        <div><dt>Net P&amp;L (closed trades)</dt><dd>{money(data.trades.net_pnl)}</dd></div>
        <div><dt>Win rate (closed trades)</dt><dd>{percent(data.trades.win_rate)}</dd></div>
        <div><dt>Profit factor (closed trades)</dt><dd>{data.trades.profit_factor?.toFixed(2) ?? "Unavailable"}</dd></div>
        <div><dt>Partial exits of open positions</dt><dd>{money(data.open_realized_pnl)} before fees</dd></div>
      </dl>
      {snapshot && <p className="text-sm">{describeAccountCheck(data.account_check)}</p>}
      <p className="text-sm">Account performance uses Alpaca’s daily one-month P&amp;L series. Trade statistics include Horizon-managed closed positions; breakeven trades count as trades but not as wins. {data.trades.trades_without_fees > 0 && data.trades.trades_without_fees + " closed trade(s) have no recorded fees, so net P&L may be too high. "}Fill prices include the bid-ask spread; the paper broker does not simulate slippage from delay, regulatory fees or dividends. Account totals may include activity outside Horizon.</p>
      {snapshot?.history_error && <p>Broker history is unavailable; returns are not estimated.</p>}
      <LineChart values={data.performance.equity_curve.map(point=>point.equity)} label="Paper account equity (USD, daily, one month)" />
      {data.performance.equity_curve.length>0 && <p className="text-xs">{new Date(data.performance.equity_curve[0].timestamp*1000).toLocaleDateString()} to {new Date(data.performance.equity_curve[data.performance.equity_curve.length-1].timestamp*1000).toLocaleDateString()}</p>}
      <section className="space-y-3"><h2 className="text-xl font-semibold">Broker open positions</h2>
        {brokerPositions.length===0 ? <p>{snapshot ? "No open positions" : "Positions unavailable"}</p> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th>Symbol</th><th>Shares</th><th>Entry price</th><th>Market value</th><th>Unrealized P&amp;L</th></tr></thead><tbody>{brokerPositions.map((item,index)=>{const row=object(item);return <tr className="border-t" key={index}>{["symbol","qty","avg_entry_price","market_value","unrealized_pl"].map(key=><td className="py-2" key={key}>{String(row[key]??"Unavailable")}</td>)}</tr>;})}</tbody></table></div>}
      </section>
      <section className="space-y-3"><h2 className="text-xl font-semibold">Horizon orders</h2><FreshnessNote section={orderPage} now={checkedAt} />
        {orders.length===0 ? <p>No orders on this page.</p> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th>Created</th><th>Ticker</th><th>Side</th><th>Status</th><th>Filled / requested</th><th>Reason / error</th></tr></thead><tbody>{orders.map(order=><tr className="border-t" key={order.id}><td className="py-2">{new Date(order.created_at).toLocaleString()}</td><td>{order.ticker}</td><td>{order.side}</td><td>{order.status}</td><td>{order.filled_quantity} / {order.quantity}</td><td>{order.reason}{order.error && " · "+order.error}</td></tr>)}</tbody></table></div>}
      </section>
      <section className="space-y-3"><h2 className="text-xl font-semibold">Closed trade history</h2><FreshnessNote section={tradePage} now={checkedAt} />
        {trades.length===0 ? <p>No closed trades on this page.</p> : <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead><tr><th>Ticker</th><th>Opened</th><th>Closed</th><th>Before fees</th><th>Fees</th><th>After fees</th></tr></thead><tbody>{trades.map(trade=><tr className="border-t" key={trade.entry_order_id}><td className="py-2">{trade.ticker}</td><td>{new Date(trade.opened_at).toLocaleString()}</td><td>{trade.closed_at ? new Date(trade.closed_at).toLocaleString() : "Open"}</td><td>{money(trade.realized_pnl)}</td><td>{trade.fees_known ? money(trade.fees) : "Not recorded"}</td><td>{trade.fees_known ? money(trade.net_pnl) : "Unknown"}</td></tr>)}</tbody></table></div>}
      </section>
      <nav className="flex gap-4" aria-label="Order and trade pages"><button disabled={offset===0} className="rounded border px-4 py-2 disabled:opacity-40" onClick={()=>navigate(offset-50)}>Previous</button><button disabled={orders.length<50&&trades.length<50} className="rounded border px-4 py-2 disabled:opacity-40" onClick={()=>navigate(offset+50)}>Next</button></nav>
    </>}
  </main>;
}
