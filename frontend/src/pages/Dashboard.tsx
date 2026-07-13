import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch } from "../api";
import { useAuth } from "../auth/AuthContext";

type Job = {
  id: number;
  title: string;
  company: string;
  location: string | null;
  url: string;
};

type Match = { job: Job; score: number };

type Phase = "idle" | "uploading" | "analyzing" | "done" | "error";

export default function Dashboard() {
  const { logout } = useAuth();
  const [file, setFile] = useState<File | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState("");
  const [resumeId, setResumeId] = useState<number | null>(null);
  const [matches, setMatches] = useState<Match[]>([]);

  async function handleUpload() {
    if (!file) return;
    setError("");
    setPhase("uploading");
    try {

      const urlResp = await apiFetch(
        `/resumes/upload-url?filename=${encodeURIComponent(file.name)}&file_size=${file.size}`,
        { method: "POST" },
      );
      if (!urlResp.ok) {
        throw new Error((await urlResp.json()).detail ?? "Could not get an upload URL.");
      }
      const { resume_id, upload_url } = await urlResp.json();


      const putResp = await fetch(upload_url, {
        method: "PUT",
        body: file,
        headers: { "Content-Type": "application/pdf" },
      });
      if (!putResp.ok) throw new Error("Uploading the file to storage failed.");


      const confirmResp = await apiFetch(`/resumes/${resume_id}/confirm`, { method: "POST" });
      if (!confirmResp.ok) throw new Error("Could not start the analysis.");


      setResumeId(resume_id);
      setPhase("analyzing");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Upload failed.");
      setPhase("error");
    }
  }

  useEffect(() => {
    if (phase !== "analyzing" || resumeId === null) return;
    let active = true;

    async function poll() {
      const resp = await apiFetch(`/resumes/${resumeId}`);
      if (!active) return;
      if (resp.ok) {
        const status = (await resp.json()).extraction?.status;
        if (status === "done") {
          const m = await apiFetch(`/resumes/${resumeId}/matches`);
          if (active && m.ok) {
            setMatches(await m.json());
            setPhase("done");
          }
          return;
        }
        if (status === "failed") {
          setError("Analysis failed. Try a different PDF.");
          setPhase("error");
          return;
        }
      }
      setTimeout(poll, 2000);
    }

    poll();
    return () => {
      active = false;
    };
  }, [phase, resumeId]);

  function reset() {
    setFile(null);
    setResumeId(null);
    setMatches([]);
    setError("");
    setPhase("idle");
  }

  return (
    <div className="min-h-screen bg-gray-50 p-8">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-center justify-between mb-8">
          <h1 className="text-2xl font-semibold text-gray-900">Find your matches</h1>
          <div className="flex items-center gap-4">
            <Link to="/history" className="text-sm text-indigo-600 hover:underline">
              History
            </Link>
            <button onClick={logout} className="text-sm text-gray-500 hover:text-gray-800">
              Log out
            </button>
          </div>
        </div>

        {(phase === "idle" || phase === "error") && (
          <div className="bg-white rounded-xl shadow p-6">
            <input
              type="file"
              accept="application/pdf"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              className="block w-full text-sm text-gray-600"
            />
            <button
              onClick={handleUpload}
              disabled={!file}
              className="mt-4 rounded-md bg-indigo-600 px-4 py-2 text-white font-medium hover:bg-indigo-700 disabled:opacity-50"
            >
              Analyze my resume
            </button>
            {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
          </div>
        )}

        {(phase === "uploading" || phase === "analyzing") && (
          <div className="bg-white rounded-xl shadow p-10 text-center">
            <div className="animate-spin h-8 w-8 border-4 border-indigo-500 border-t-transparent rounded-full mx-auto" />
            <p className="mt-4 text-gray-600">
              {phase === "uploading" ? "Uploading…" : "Analyzing your resume…"}
            </p>
          </div>
        )}

        {phase === "done" && (
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-medium text-gray-800">{matches.length} matches</h2>
              <button onClick={reset} className="text-sm text-indigo-600 hover:underline">
                Upload another
              </button>
            </div>
            {matches.map((m) => (
              <a
                key={m.job.id}
                href={m.job.url}
                target="_blank"
                rel="noreferrer"
                className="block bg-white rounded-lg shadow p-4 hover:shadow-md"
              >
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium text-gray-900">{m.job.title}</p>
                    <p className="text-sm text-gray-500">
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
    </div>
  );
}
