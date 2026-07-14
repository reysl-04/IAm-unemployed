import { useEffect, useState } from "react";
import { apiFetch } from "../api";
import { AppHeader } from "../components/AppHeader";

type Profile = { name: string; email: string };

export default function Settings() {
  const [profile, setProfile] = useState<Profile | null>(null);
  const [confirm, setConfirm] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    (async () => {
      const resp = await apiFetch("/me");
      if (resp.ok) setProfile(await resp.json());
    })();
  }, []);

  async function deleteAccount() {
    setError("");
    setDeleting(true);
    const resp = await apiFetch("/me", { method: "DELETE" });
    if (resp.ok) {
      // The account is gone. A full reload drops the in-memory access token and
      // lands on the marketing page; the now-useless refresh cookie just fails
      // the next silent refresh harmlessly.
      window.location.href = "/";
    } else {
      setDeleting(false);
      setError("Could not delete your account. Please try again.");
    }
  }

  return (
    <div className="min-h-screen bg-slate-100">
      <AppHeader />
      <main className="max-w-3xl mx-auto px-6 py-10">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900">Settings</h1>
        <p className="mt-1 text-slate-500">Manage your account.</p>

        <div className="mt-8 rounded-lg border border-slate-200 bg-white p-5">
          <h2 className="font-semibold text-slate-900">Account</h2>
          {profile ? (
            <dl className="mt-3 space-y-1 text-sm">
              <div className="flex gap-3">
                <dt className="w-16 text-slate-500">Name</dt>
                <dd className="text-slate-800">{profile.name}</dd>
              </div>
              <div className="flex gap-3">
                <dt className="w-16 text-slate-500">Email</dt>
                <dd className="text-slate-800">{profile.email}</dd>
              </div>
            </dl>
          ) : (
            <p className="mt-3 text-sm text-slate-400">Loading…</p>
          )}
        </div>

        <div className="mt-6 rounded-lg border border-red-200 bg-red-50 p-5">
          <h2 className="font-semibold text-red-800">Delete account</h2>
          <p className="mt-2 text-sm text-red-700">
            This permanently deletes your account and every resume, extraction, and match tied to
            it, including the files in storage. This cannot be undone.
          </p>
          <label className="mt-4 block text-sm text-red-800">
            Type <span className="font-mono font-semibold">DELETE</span> to confirm
            <input
              value={confirm}
              onChange={(e) => setConfirm(e.target.value)}
              className="mt-1 block w-48 rounded-md border border-red-300 px-3 py-2 text-slate-900 focus:border-red-500 focus:ring-2 focus:ring-red-200 focus:outline-none"
            />
          </label>
          <button
            onClick={deleteAccount}
            disabled={confirm !== "DELETE" || deleting}
            className="mt-4 rounded-md bg-red-600 px-5 py-2.5 text-white font-medium hover:bg-red-700 disabled:opacity-50"
          >
            {deleting ? "Deleting…" : "Delete my account"}
          </button>
          {error && <p className="mt-3 text-sm text-red-700">{error}</p>}
        </div>
      </main>
    </div>
  );
}
