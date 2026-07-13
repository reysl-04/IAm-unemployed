import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch } from "../api";
import { useAuth } from "../auth/AuthContext";

type Resume = {
  id: number;
  filename: string;
  created_at: string;
  extraction: { status: string } | null;
};

type Job = { id: number; title: string; company: string; location: string | null; url: string };
type Match = { job: Job; score: number };

const badgeStyles: Record<string, string> = {
  done: "bg-green-100 text-green-700",
  processing: "bg-yellow-100 text-yellow-700",
  pending: "bg-gray-100 text-gray-600",
  failed: "bg-red-100 text-red-700",
};

export default function History() {
  const { logout } = useAuth();
  const [resumes, setResumes] = useState<Resume[]>([]);
  const [loading, setLoading] = useState(true);
  const [openId, setOpenId] = useState<number | null>(null);
  const [matches, setMatches] = useState<Match[]>([]);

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

  return (
    <div className="min-h-screen bg-gray-50 p-8">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-center justify-between mb-8">
          <h1 className="text-2xl font-semibold text-gray-900">Upload history</h1>
          <div className="flex items-center gap-4">
            <Link to="/dashboard" className="text-sm text-indigo-600 hover:underline">
              New upload
            </Link>
            <button onClick={logout} className="text-sm text-gray-500 hover:text-gray-800">
              Log out
            </button>
          </div>
        </div>

        {loading && <p className="text-gray-500">Loading…</p>}

        {!loading && resumes.length === 0 && (
          <p className="text-gray-500">
            No resumes yet.{" "}
            <Link to="/dashboard" className="text-indigo-600 hover:underline">
              Upload one
            </Link>
            .
          </p>
        )}

        <div className="space-y-3">
          {resumes.map((r) => (
            <div key={r.id} className="bg-white rounded-lg shadow p-4">
              <div className="flex items-center justify-between">
                <div>
                  <p className="font-medium text-gray-900">{r.filename}</p>
                  <p className="text-sm text-gray-500">
                    {new Date(r.created_at).toLocaleString()}
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <span
                    className={`text-xs px-2 py-1 rounded-full ${
                      badgeStyles[r.extraction?.status ?? ""] ?? "bg-gray-100 text-gray-600"
                    }`}
                  >
                    {r.extraction?.status ?? "unknown"}
                  </span>
                  {r.extraction?.status === "done" && (
                    <button
                      onClick={() => toggleMatches(r.id)}
                      className="text-sm text-indigo-600 hover:underline"
                    >
                      {openId === r.id ? "Hide" : "View matches"}
                    </button>
                  )}
                </div>
              </div>

              {openId === r.id && (
                <div className="mt-4 space-y-2 border-t border-gray-100 pt-4">
                  {matches.length === 0 && <p className="text-sm text-gray-400">No matches.</p>}
                  {matches.map((m) => (
                    <a
                      key={m.job.id}
                      href={m.job.url}
                      target="_blank"
                      rel="noreferrer"
                      className="block rounded-md border border-gray-100 p-3 hover:bg-gray-50"
                    >
                      <div className="flex items-center justify-between">
                        <div>
                          <p className="text-sm font-medium text-gray-900">{m.job.title}</p>
                          <p className="text-xs text-gray-500">
                            {m.job.company}
                            {m.job.location ? ` · ${m.job.location}` : ""}
                          </p>
                        </div>
                        <span className="text-sm font-semibold text-indigo-600">
                          {Math.round(m.score * 100)}%
                        </span>
                      </div>
                    </a>
                  ))}
                </div>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
