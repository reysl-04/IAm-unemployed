import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

const GITHUB_URL = "https://github.com/reysl-04/IAm-Unemployed";

const steps = [
  {
    n: "01",
    title: "Upload your resume",
    body: "PDF only. No other file types are supported.",
  },
  {
    n: "02",
    title: "AI reads it",
    body: "A language model extracts your skills, titles, and a short profile. Which then are normalized and embedded into a vector representation.",
  },
  {
    n: "03",
    title: "Semantic match",
    body: "Your profile is matched against live listings by meaning, not keyword overlap.",
  },
  {
    n: "04",
    title: "Apply",
    body: "Get ranked matches and click straight through to the original posting.",
  },
];

const stack = [
  "FastAPI",
  "async SQLAlchemy",
  "Postgres + pgvector",
  "arq workers",
  "Groq (LLM)",
  "Voyage (embeddings)",
  "React + Vite",
  "Docker",
];

const flow = [
  { code: "resume.pdf", sub: "PDF upload", accent: false },
  { code: "llm.extract()", sub: "skills, titles, profile", accent: false },
  { code: "embed()", sub: "vector (Voyage)", accent: false },
  { code: "pgvector <=>", sub: "ranked, scored jobs", accent: true },
];

export default function Landing() {
  const { token } = useAuth();

  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      {/* Full-viewport banner: nav + hero fill the first screen */}
      <div className="min-h-screen flex flex-col">
        {/* Nav */}
        <header>
          <div className="max-w-5xl mx-auto flex items-center justify-between px-6 py-8">
            <span className="text-slate-500 font-mono font-semibold tracking-tight">IAm-Unemployed</span>
            <nav className="flex items-center text-sm text-slate-500 tracking-wider">
              {token ? (
                <Link
                  to="/dashboard"
                  className="rounded-md text-white bg-teal-600 px-4 py-2 hover:bg-teal-700"
                >
                  Go to dashboard
                </Link>
              ) : (
                <div className="flex items-center gap-8">
                  <Link to="/login" className="px-3 py-2 hover:text-slate-300">
                    Log in
                  </Link>
                  <Link
                    to="/register"
                    className="rounded-md text-white bg-teal-600 px-6 py-2 hover:bg-teal-700"
                  >
                    Sign up
                  </Link>
                </div>
              )}
            </nav>
          </div>
        </header>

        {/* Hero */}
        <section className="flex-1 flex items-center px-6 py-12">
          <div className="max-w-5xl mx-auto w-full grid lg:grid-cols-2 gap-12 items-center">
            {/* Left: copy */}
            <div className="text-center lg:text-left">
              <p className="text-xs font-semibold uppercase tracking-widest text-teal-700 mb-4">
                Full-stack portfolio project
              </p>
              <h1 className="text-3xl sm:text-4xl md:text-5xl font-bold tracking-tight leading-tight">
                Ranking jobs
                <br />
                by what your resume means.
              </h1>
              <p className="mt-5 text-lg text-slate-600 leading-relaxed max-w-md mx-auto lg:mx-0">
                Upload a PDF. A language model pulls out your skills and experience, turns them into a
                vector, and finds the closest live listings with pgvector.
              </p>
              {!token && (
                <div className="mt-8 flex flex-wrap items-center justify-center gap-3 tracking-wider lg:justify-start">
                  <Link
                    to="/register"
                    className="rounded-md bg-teal-600 px-6 py-3 text-white font-medium hover:bg-teal-700"
                  >
                    Try it
                  </Link>
                  <a
                    href={GITHUB_URL}
                    target="_blank"
                    rel="noreferrer"
                    className="rounded-md border border-slate-300 px-6 py-3 font-medium text-slate-700 hover:border-slate-400 hover:bg-white"
                  >
                    View source
                  </a>
                </div>
              )}
            </div>

            {/* Right: the real pipeline as a flow diagram */}
            <div className="w-full max-w-sm mx-auto lg:mx-0 lg:ml-auto">
              <div className="rounded-2xl border border-slate-200 bg-white/70 p-6 shadow-sm">
                <p className="font-mono text-xs text-slate-400 mb-4">how a match is made</p>
                {flow.map((f, i) => (
                  <div key={f.code}>
                    <div
                      className={`rounded-lg border px-4 py-3 shadow-sm ${
                        f.accent ? "border-teal-400 bg-teal-50" : "border-slate-200 bg-white"
                      }`}
                    >
                      <p className="font-mono text-sm font-medium text-slate-800">{f.code}</p>
                      <p className="text-xs text-slate-500 mt-0.5">{f.sub}</p>
                    </div>
                    {i < flow.length - 1 && <div className="mx-auto h-5 w-px bg-slate-300" />}
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>
      </div>

      {/* How it works */}
      <section className="border-y border-slate-200 bg-white">
        <div className="max-w-5xl mx-auto px-6 py-16 sm:py-20">
          <h2 className="text-sm font-semibold uppercase tracking-widest text-teal-700 mb-10">
            How it works
          </h2>
          <div className="grid gap-x-8 gap-y-10 sm:grid-cols-2 lg:grid-cols-4">
            {steps.map((s, i) => (
              <div key={s.n} className={i > 0 ? "lg:border-l lg:border-slate-200 lg:pl-8" : ""}>
                <div className="text-4xl font-bold text-teal-600/20 mb-3">{s.n}</div>
                <h3 className="font-semibold mb-1 text-slate-900">{s.title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{s.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* About */}
      <section className="max-w-5xl mx-auto px-6 py-16 sm:py-20">
        <div className="max-w-2xl">
          <h2 className="text-sm font-semibold uppercase tracking-widest text-teal-700 mb-4">
            About this project
          </h2>
          <p className="text-lg text-slate-700 leading-relaxed">
            I built this to practice a production-style full-stack system end to end: an async API,
            background workers, an LLM extraction step, vector search, auth with email verification,
            and a test suite.
          </p>
          <div className="mt-6 flex flex-wrap gap-2">
            {stack.map((t) => (
              <span
                key={t}
                className="font-mono text-xs border border-slate-200 bg-white rounded px-2.5 py-1 text-slate-600"
              >
                {t}
              </span>
            ))}
          </div>
          <a
            href={GITHUB_URL}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1 mt-8 text-sm font-medium text-teal-700 hover:underline"
          >
            View the source on GitHub →
          </a>
        </div>
      </section>

      <footer className="bg-slate-600">
        <div className="max-w-5xl mx-auto flex items-center justify-between gap-4 px-6 py-8 text-xs text-slate-300">
          <span className="italic">IAm-Unemployed, a portfolio project. Created @ 2026</span>
          <Link to="/privacy" className="hover:text-white">
            Privacy
          </Link>
        </div>
      </footer>
    </div>
  );
}
