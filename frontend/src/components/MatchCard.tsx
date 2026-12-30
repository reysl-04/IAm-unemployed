export type Job = {
  id: number;
  source: string;
  title: string;
  company: string;
  location: string | null;
  url: string;
};

export type Match = { job: Job; score: number };

// Credit line per job source. The sources' API terms require it: Adzuna asks for
// "Jobs by Adzuna" on every displayed advert; Remote OK asks for a followed link
// back naming it as the source. rel="noopener" (not "noreferrer") so the source
// can see the traffic it is credited for.
const SOURCE_CREDITS: Record<string, { prefix: string; name: string; href: string }> = {
  adzuna: { prefix: "Jobs by", name: "Adzuna", href: "https://www.adzuna.com" },
  remoteok: { prefix: "via", name: "Remote OK", href: "https://remoteok.com" },
  ai_dev_jobs: { prefix: "via", name: "AI Dev Jobs", href: "https://aidevboard.com" },
};

function SourceCredit({ source }: { source: string }) {
  const credit = SOURCE_CREDITS[source];
  if (!credit) return null;
  return (
    <p className="mt-2 text-xs text-slate-400">
      {credit.prefix}{" "}
      <a
        href={credit.href}
        target="_blank"
        rel="noopener"
        className="font-medium text-slate-500 hover:underline"
      >
        {credit.name}
      </a>
    </p>
  );
}

// One job match: title, company/location, an outbound link, a teal score bar, and
// the job source's credit. Shared by the Dashboard results and the History page so
// both stay consistent. The card is a <div> (not one big <a>) because the credit is
// its own link, and HTML doesn't allow a link inside a link.
export function MatchCard({ match }: { match: Match }) {
  const pct = Math.round(match.score * 100);
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-4 transition hover:border-slate-300 hover:shadow-sm">
      <a href={match.job.url} target="_blank" rel="noreferrer" className="block">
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
      <SourceCredit source={match.job.source} />
    </div>
  );
}
