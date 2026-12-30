import { Link } from "react-router-dom";

const GITHUB_URL = "https://github.com/reysl-04/IAm-Unemployed";

const thirdParties = [
  { name: "Groq", role: "runs the language model that reads your resume and extracts a profile" },
  { name: "Voyage AI", role: "turns that profile into the embedding vector used for matching" },
  { name: "Cloudflare R2", role: "stores the uploaded PDF" },
];

export default function Privacy() {
  return (
    <div className="min-h-screen bg-slate-100 text-slate-900">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-3xl mx-auto flex items-center justify-between px-6 py-4">
          <Link
            to="/"
            className="font-mono font-semibold tracking-tight text-slate-700 hover:text-slate-900"
          >
            IAm-Unemployed
          </Link>
          <Link to="/" className="text-sm text-slate-600 hover:text-slate-900">
            Back home
          </Link>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-6 py-12">
        <p className="text-xs font-semibold uppercase tracking-widest text-teal-700 mb-3">
          Portfolio project
        </p>
        <h1 className="text-3xl font-bold tracking-tight">Privacy</h1>
        <p className="mt-3 text-slate-600 leading-relaxed">
          This is a portfolio project, not a commercial product. The following page describes
          what happens with the data provided by the user.
        </p>

        <div className="mt-10 space-y-8 text-slate-700 leading-relaxed">
          <section>
            <h2 className="text-lg font-semibold text-slate-900">What it collects</h2>
            <ul className="mt-2 list-disc pl-5 space-y-1">
              <li>Your name, email, and a hashed password, used only to sign you in.</li>
              <li>The resume PDF you upload.</li>
              <li>
                Text and a structured profile extracted from that PDF, plus an embedding vector
                generated from it.
              </li>
            </ul>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-slate-900">Third-party AI services</h2>
            <p className="mt-2">
              To match your resume, its contents are sent to a few external providers. Your resume
              text leaves this server and is processed by:
            </p>
            <ul className="mt-2 list-disc pl-5 space-y-1">
              {thirdParties.map((p) => (
                <li key={p.name}>
                  <span className="font-medium text-slate-900">{p.name}</span> {p.role}.
                </li>
              ))}
            </ul>
            <p className="mt-2 text-sm text-slate-500">
              Each provider handles data under its own policy, not this project's. Notably,{" "}
              <a
                href="https://www.voyageai.com/privacy"
                target="_blank"
                rel="noreferrer"
                className="text-teal-700 hover:underline"
              >
                Voyage AI's privacy policy
              </a>{" "}
              allows it to use submitted content to improve its models unless the account has
              opted out, so assume the profile text built from your resume may be used that way.
              Once data has been sent to a provider, it is outside this project's control. This is
              one more reason to try it with a sample resume.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-slate-900">Deleting your data</h2>
            <p className="mt-2">
              You can delete any resume from the History page. Deleting a resume removes the stored
              PDF and every record derived from it: the extracted text, profile, embedding, and job
              matches. 
              
              You can also delete your account from the Settings page, which removes your username email 
              and password along all resume uploads associated to your account. 

              This is immediate and permanent.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-slate-900">Using it</h2>
            <p className="mt-2">
              Because this is a demo, feel free to try it with a sample or non-personal resume rather
              than one full of sensitive details. Any PDF works.
            </p>
          </section>

          <section>
            <h2 className="text-lg font-semibold text-slate-900">Contact</h2>
            <p className="mt-2">
              Questions? Open an issue on the{" "}
              <a
                href={GITHUB_URL}
                target="_blank"
                rel="noreferrer"
                className="text-teal-700 hover:underline"
              >
                project's GitHub
              </a>
              .
            </p>
          </section>

          <p className="text-sm text-slate-400">Provided as-is, with no warranty.</p>
        </div>
      </main>
    </div>
  );
}
