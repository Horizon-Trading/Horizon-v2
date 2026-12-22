import type { ReactNode } from "react";
import type { Signal } from "@/lib/types/Signal";
import { describeOutcome, explainScore } from "@/lib/explain";
import { eventChart, type Fill } from "@/lib/eventChart";
import { describeDirection } from "@/lib/signalList";
import ComparableSignals from "./ComparableSignals";
import EventChart from "./EventChart";
import NewsCard from "./NewsCard";
import QuantResults from "./QuantResults";
import SignalTiming from "./SignalTiming";

const H2 = "text-xl font-semibold";

// The same account of a signal for real and sample records: the news, what was
// known when it was scored, then what happened. `trade` describes the paper trade
// and `fills` are its simulated purchases and sales.
export default function SignalExplanation({ signal, trade, fills, details }: { signal: Signal; trade: ReactNode; fills: Fill[]; details?: ReactNode }) {
  const { score, parts, probability, paths, horizonDays, rescored } = explainScore(signal);
  const chart = eventChart(signal, fills);
  const first = signal.predictions?.[0], snapshot = signal.market_snapshot;
  const direction = describeDirection(first ? first.direction : (signal.direction ?? null));
  return <>
    <section className="space-y-3"><h2 className={H2}>The news</h2>
      {signal.news_event ? <NewsCard news={signal.news_event} /> : <p>The news for this signal is not available.</p>}
    </section>

    <section className="space-y-5"><h2 className="border-t pt-5 text-2xl font-bold">Known when the signal was created</h2>
      <div className="space-y-3"><h3 className={H2}>Score: {score === null ? "none" : score.toFixed(0) + " of 100"}</h3>
        <p>{direction.text}. The score ranks signals against each other. It is not a probability.</p>
        {rescored && <p className="text-sm">The first score was not kept. This one was calculated later.</p>}
        {parts.length === 0 ? <p>How this score was calculated was not recorded.</p>
          : <dl className="space-y-3 text-sm">{parts.map(part => <div key={part.name}>
              <dt className="font-semibold">{part.name}: {part.points.toFixed(1)} of {part.of} points</dt><dd>{part.detail}</dd></div>)}</dl>}
      </div>
      {probability !== null && <div className="space-y-3"><h3 className={H2}>Model probability of a gain: {(probability * 100).toFixed(1)}%</h3>
        <p className="text-sm">The share of {paths === null ? "" : paths.toLocaleString() + " "}simulated price paths that ended higher. The model uses past prices only, not the news, and is not a calibrated forecast.</p>
        <p className="text-sm">Forecast window: {horizonDays === null ? "not recorded" : horizonDays + " trading days"}.</p>
      </div>}
      <div className="space-y-3"><h3 className={H2}>Price</h3>
        {snapshot ? <p className="text-sm">{signal.ticker} last traded at {snapshot.price.toLocaleString("en-US", { style: "currency", currency: "USD" })}.
          {" "}Volume so far that day: {snapshot.volume?.toLocaleString() ?? "unknown"}{signal.news_event?.provider === "sample" ? " (invented)" : " (IEX only)"}.</p> : <p>No price was captured.</p>}
      </div>
      <ComparableSignals comparable={signal.comparable} />
      <SignalTiming timing={signal.timing} />
    </section>

    <section className="space-y-5"><h2 className="border-t pt-5 text-2xl font-bold">What happened later</h2>
      <div className="space-y-3"><h3 className={H2}>Price move</h3><p>{describeOutcome(signal.outcome)}</p>
        {chart ? <EventChart data={chart} ticker={signal.ticker} /> : <p className="text-sm">There are too few daily prices to draw a chart.</p>}</div>
      {trade}
    </section>

    <section className="space-y-5"><h2 className="border-t pt-5 text-2xl font-bold">More detail</h2>
      {details}
      <QuantResults signal={signal} />
    </section>
  </>;
}
