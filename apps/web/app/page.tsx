import Image from "next/image";
import Link from "next/link";
import BetaForm from "./components/BetaForm";
import screenshot from "./sample-signal.jpg";

const SAMPLE_SIGNAL = "/sample/signals/5a3b1e00-0004-4000-8000-000000000011";

const STEPS = [
  ["Read the news", "Horizon takes each story as it is published and finds the companies it affects."],
  ["Score the signal", "Every score comes with its reasons and the prices it was based on."],
  ["Check the past", "See how prices moved after earlier signals of the same kind, including the ones that failed."],
];

export default function LandingPage() {
  return <main className="mx-auto w-full max-w-5xl space-y-12 px-6 py-10">
    <section className="grid items-center gap-8 lg:grid-cols-2">
      <div className="space-y-5">
        <h1 className="text-4xl font-bold leading-tight text-balance">News just hit a stock you follow. What happened the last time?</h1>
        <p className="text-lg">Horizon scores market news for the symbols you watch and shows you the evidence behind each score.</p>
        <Link className="inline-flex min-h-12 items-center rounded bg-blue-700 px-6 font-semibold text-white hover:bg-blue-800" href={SAMPLE_SIGNAL}>Open a sample signal</Link>
        <p className="text-sm">No sign-up needed. The sample uses invented companies and prices.</p>
      </div>
      <figure className="space-y-2">
        <Image src={screenshot} preload sizes="(min-width: 1024px) 480px, 100vw" className="h-auto w-full rounded border border-gray-300 dark:border-gray-700"
          alt="A Horizon signal page: the headline, a score out of 100 and the reasons for it" />
        <figcaption className="text-sm">A signal page in Horizon, showing invented sample data.</figcaption>
      </figure>
    </section>
    <ol className="grid gap-6 sm:grid-cols-3">{STEPS.map(([title, text]) => <li key={title} className="space-y-1"><h2 className="font-semibold">{title}</h2><p>{text}</p></li>)}</ol>
    <section className="space-y-2 rounded border border-gray-300 p-5 dark:border-gray-700">
      <h2 className="text-xl font-semibold">Paper trading only</h2>
      <p>Horizon tests its signals in a simulated account. It never buys or sells with real money, for itself or for you. Simulated results can differ from real trading, and nothing here is investment advice.</p>
    </section>
    <section id="beta" className="space-y-4">
      <h2 className="text-xl font-semibold">Join the beta</h2>
      <p>Horizon is opening to a small group of people who trade around news. Beta members get their own watchlists and alerts. Access is by invitation.</p>
      <BetaForm />
      <p><Link className="inline-flex min-h-11 items-center text-blue-600 underline dark:text-blue-400" href="/signals">Already invited? Sign in</Link></p>
    </section>
  </main>;
}
