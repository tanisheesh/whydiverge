import { BENCHMARK_PROGRAMS, RESULTS } from "@/data/content";

export function ResultsTable() {
  return (
    <table className="w-full border-collapse text-left text-[15px]">
      <caption className="sr-only">
        Results on {BENCHMARK_PROGRAMS} benchmark programs, on Windows and Linux
      </caption>
      <thead>
        <tr className="border-b border-line text-sm text-quiet">
          <th scope="col" className="py-2 pr-4 font-medium">
            {BENCHMARK_PROGRAMS} programs
          </th>
          <th scope="col" className="py-2 pr-4 text-right font-medium">
            Windows
          </th>
          <th scope="col" className="py-2 text-right font-medium">
            Linux
          </th>
        </tr>
      </thead>
      <tbody>
        {RESULTS.map(({ metric, windows, linux }) => (
          <tr key={metric} className="border-b border-line">
            <th scope="row" className="py-3 pr-4 font-normal">
              {metric}
            </th>
            <td className="py-3 pr-4 text-right font-mono whitespace-nowrap tabular-nums">
              {windows}
            </td>
            <td className="py-3 text-right font-mono whitespace-nowrap tabular-nums">{linux}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
