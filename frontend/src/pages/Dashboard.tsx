import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch, errorMessage } from "../api";
import { AppHeader } from "../components/AppHeader";
import { MatchCard, type Match } from "../components/MatchCard";

type Phase = "idle" | "uploading" | "analyzing" | "done" | "error";

export default function Dashboard() {
  const [file, setFile] = useState<File | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const [error, setError] = useState("");
  const [resumeId, setResumeId] = useState<number | null>(null);
  const [matches, setMatches] = useState<Match[]>([]);
  const inputRef = useRef<HTMLInputElement>(null);

  // Accept a file only if it's a PDF; surface a friendly error otherwise.
  function pickFile(f: File | null | undefined) {
    if (!f) return;
    if (f.type === "application/pdf") {
      setFile(f);
      setError("");
    } else {
      setError("Please choose a PDF file.");
    }
  }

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
        throw new Error(errorMessage(await urlResp.json(), "Could not get an upload URL."));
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
    <div className="min-h-screen bg-slate-100">
      <AppHeader />
      <main className="max-w-3xl mx-auto px-6 py-10">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Find your matches</h1>
        <p className="mt-1 text-slate-500">Upload your resume and get ranked job matches.</p>

        <div className="mt-8">
          {(phase === "idle" || phase === "error") && (
            <div>
              <div
                onClick={() => inputRef.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();
                  setDragOver(true);
                }}
                onDragLeave={() => setDragOver(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setDragOver(false);
                  pickFile(e.dataTransfer.files?.[0]);
                }}
                className={`cursor-pointer rounded-xl border-2 border-dashed p-10 text-center transition ${
                  dragOver
                    ? "border-teal-400 bg-teal-50"
                    : "border-slate-300 bg-white hover:border-slate-400"
                }`}
              >
                <input
                  ref={inputRef}
                  type="file"
                  accept="application/pdf"
                  className="hidden"
                  onChange={(e) => pickFile(e.target.files?.[0])}
                />
                <svg
                  className="mx-auto mb-3 h-8 w-8 text-slate-400"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth={1.5}
                  viewBox="0 0 24 24"
                >
                  <path
                    strokeLinecap="round"
                    strokeLinejoin="round"
                    d="M12 16.5V6m0 0L7.5 10.5M12 6l4.5 4.5M4.5 18h15"
                  />
                </svg>
                {file ? (
                  <p className="text-slate-700">
                    Selected <span className="font-medium text-slate-900">{file.name}</span>
                  </p>
                ) : (
                  <>
                    <p className="font-medium text-slate-700">Drop your resume here</p>
                    <p className="mt-1 text-sm text-slate-500">or click to browse (PDF only)</p>
                  </>
                )}
              </div>

              <button
                onClick={handleUpload}
                disabled={!file}
                className="mt-4 rounded-md bg-teal-600 px-5 py-2.5 text-white font-medium hover:bg-teal-700 disabled:opacity-50"
              >
                Analyze my resume
              </button>
              {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

              <p className="mt-4 text-xs text-slate-500">
                Demo project, so feel free to use a sample or non-personal resume. Your resume is
                processed by third-party AI services (Groq, Voyage);{" "}
                <Link to="/privacy" className="text-teal-700 hover:underline">
                  how your data is used
                </Link>
                .
              </p>
            </div>
          )}

          {(phase === "uploading" || phase === "analyzing") && (
            <div className="rounded-xl border border-slate-200 bg-white p-12 text-center">
              <div className="mx-auto h-8 w-8 animate-spin rounded-full border-4 border-teal-500 border-t-transparent" />
              <p className="mt-4 text-slate-600">
                {phase === "uploading" ? "Uploading…" : "Analyzing your resume…"}
              </p>
              <p className="mt-1 text-sm text-slate-400">This can take a few seconds.</p>
            </div>
          )}

          {phase === "done" && (
            <div>
              <div className="flex items-center justify-between">
                <h2 className="text-lg font-semibold text-slate-800">
                  {matches.length} {matches.length === 1 ? "match" : "matches"}
                </h2>
                <button
                  onClick={reset}
                  className="text-sm font-medium text-teal-700 hover:underline"
                >
                  Upload another
                </button>
              </div>
              {matches.length === 0 ? (
                <p className="mt-6 text-slate-500">No matches found for this resume.</p>
              ) : (
                <div className="mt-4 space-y-3">
                  {matches.map((m) => (
                    <MatchCard key={m.job.id} match={m} />
                  ))}
                </div>
              )}
            </div>
          )}
        </div>
      </main>
    </div>
  );
}
