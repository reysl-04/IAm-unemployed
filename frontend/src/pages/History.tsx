import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch } from "../api";
import { AppHeader } from "../components/AppHeader";
import { MatchCard, type Match } from "../components/MatchCard";

type Resume = {
  id: number;
  filename: string;
  created_at: string;
  extraction: { status: string } | null;
};

const badgeStyles: Record<string, string> = {
  done: "bg-teal-50 text-teal-700 border-teal-200",
  processing: "bg-amber-50 text-amber-700 border-amber-200",
  pending: "bg-slate-100 text-slate-600 border-slate-200",
  failed: "bg-red-50 text-red-700 border-red-200",
};

export default function History() {
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [loading, setLoading] = useState(true);
  const [openId, setOpenId] = useState<number | null>(null);
  const [matches, setMatches] = useState<Match[]>([]);
  const [deletingId, setDeletingId] = useState<number | null>(null);

  useEffect(() => {
    (async () => {
      const resp = await apiFetch("/resumes");
      if (resp.ok) setResumes(await resp.json());
      setLoading(false);
    })();
  }, []);

  // Toggle a resume open/closed; fetch its matches the first time it's opened.
  async function toggleMatches(id: number) {
    if (openId === id) {
      setOpenId(null);
      return;
    }
    setOpenId(id);
    setMatches([]);
    const resp = await apiFetch(`/resumes/${id}/matches`);
    if (resp.ok) setMatches(await resp.json());
  }

  async function deleteResume(id: number) {
    if (!window.confirm("Delete this resume and its matches? This cannot be undone.")) return;
    setDeletingId(id);
    const resp = await apiFetch(`/resumes/${id}`, { method: "DELETE" });
    setDeletingId(null);
    if (resp.ok) {
      setResumes((prev) => prev.filter((r) => r.id !== id));
      if (openId === id) setOpenId(null);
    } else {
      window.alert("Could not delete the resume. Please try again.");
    }
  }

  return (
    <div className="min-h-screen bg-slate-100">
      <AppHeader />
      <main className="max-w-3xl mx-auto px-6 py-10">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Upload history</h1>
        <p className="mt-1 text-slate-500">Your past resumes and their matches.</p>

        {loading && <p className="mt-8 text-slate-500">Loading…</p>}

        {!loading && resumes.length === 0 && (
          <p className="mt-8 text-slate-500">
            No resumes yet.{" "}
            <Link to="/dashboard" className="text-teal-700 hover:underline">
              Upload one
            </Link>
            .
          </p>
        )}

        <div className="mt-8 space-y-3">
          {resumes.map((r) => {
            const status = r.extraction?.status ?? "unknown";
            return (
              <div key={r.id} className="rounded-lg border border-slate-200 bg-white p-4">
                <div className="flex items-center justify-between gap-4">
                  <div className="min-w-0">
                    <p className="font-medium text-slate-900 truncate">{r.filename}</p>
                    <p className="text-sm text-slate-500">
                      {new Date(r.created_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-3 shrink-0">
                    <span
                      className={`rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                        badgeStyles[status] ?? "bg-slate-100 text-slate-600 border-slate-200"
                      }`}
                    >
                      {status}
                    </span>
                    {r.extraction?.status === "done" && (
                      <button
                        onClick={() => toggleMatches(r.id)}
                        className="text-sm font-medium text-teal-700 hover:underline"
                      >
                        {openId === r.id ? "Hide" : "View matches"}
                      </button>
                    )}
                    <button
                      onClick={() => deleteResume(r.id)}
                      disabled={deletingId === r.id}
                      className="text-sm font-medium text-slate-400 hover:text-red-600 disabled:opacity-50"
                    >
                      {deletingId === r.id ? "Deleting…" : "Delete"}
                    </button>
                  </div>
                </div>

                {openId === r.id && (
                  <div className="mt-4 space-y-2 border-t border-slate-100 pt-4">
                    {matches.length === 0 && <p className="text-sm text-slate-400">No matches.</p>}
                    {matches.map((m) => (
                      <MatchCard key={m.job.id} match={m} />
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </main>
    </div>
  );
}
