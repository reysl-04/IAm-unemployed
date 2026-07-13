export type Job = {
  id: number;
  title: string;
  company: string;
  location: string | null;
  url: string;
};

export type Match = { job: Job; score: number };

// One job match: title, company/location, an outbound link, and a teal score bar.
// Shared by the Dashboard results and the History page so both stay consistent.
export function MatchCard({ match }: { match: Match }) {
  const pct = Math.round(match.score * 100);
  return (
    <a
      href={match.job.url}
      target="_blank"
      rel="noreferrer"
      className="block rounded-lg border border-slate-200 bg-white p-4 transition hover:border-slate-300 hover:shadow-sm"
    >
      <div className="flex items-start justify-between gap-4">
        <div className="min-w-0">
          <p className="font-medium text-slate-900 truncate">{match.job.title}</p>
          <p className="mt-0.5 text-sm text-slate-500 truncate">
            {match.job.company}
            {match.job.location ? ` · ${match.job.location}` : ""}
          </p>
        </div>
        <span className="shrink-0 font-mono text-sm font-semibold text-teal-700">{pct}%</span>
      </div>
      <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-slate-100">
        <div className="h-full rounded-full bg-teal-500" style={{ width: `${pct}%` }} />
      </div>
    </a>
  );
}
