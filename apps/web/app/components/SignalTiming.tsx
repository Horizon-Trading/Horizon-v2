import type { TimingStage } from "@/lib/types/Signal";
import { describeStage } from "@/lib/timing";

export default function SignalTiming({ timing }: { timing: TimingStage[] }) {
  return <section className="space-y-3"><h3 className="text-xl font-semibold">Timing</h3>
    <div className="overflow-x-auto"><table className="w-full text-left text-sm">
      <thead><tr><th className="p-2">Stage</th><th className="p-2">Time (UTC)</th><th className="p-2">After publication</th></tr></thead>
      <tbody>{timing.map(stage => { const row = describeStage(stage); return <tr className="border-t" key={stage.stage}>
        <td className="p-2">{row.name}</td><td className="p-2">{row.time}</td>
        <td className="p-2">{row.delay}{row.warning && <strong className="block text-amber-700 dark:text-amber-300">{row.warning}</strong>}</td>
      </tr>; })}</tbody>
    </table></div>
  </section>;
}
