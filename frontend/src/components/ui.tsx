import type { ReactNode } from "react";
import { Link } from "react-router-dom";

export function AuthLayout({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div className="min-h-screen flex flex-col items-center justify-center bg-slate-100 p-4">
      <Link
        to="/"
        className="mb-6 font-mono font-semibold tracking-tight text-slate-500 hover:text-slate-700"
      >
        IAm-Unemployed
      </Link>
      <div className="w-full max-w-sm bg-white rounded-2xl border border-slate-200 shadow-sm p-8">
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 mb-6 text-center">
          {title}
        </h1>
        {children}
      </div>
    </div>
  );
}

export function Field({
  label,
  value,
  onChange,
  type = "text",
}: {
  label: string;
  value: string;
  onChange: (v: string) => void;
  type?: string;
}) {
  return (
    <label className="block text-left">
      <span className="text-sm font-medium text-slate-700">{label}</span>
      <input
        type={type}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        required
        className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 text-slate-900 focus:border-teal-500 focus:ring-2 focus:ring-teal-200 focus:outline-none"
      />
    </label>
  );
}

export function SubmitButton({ loading, children }: { loading: boolean; children: ReactNode }) {
  return (
    <button
      type="submit"
      disabled={loading}
      className="w-full rounded-md bg-teal-600 px-4 py-2 text-white font-medium hover:bg-teal-700 disabled:opacity-50"
    >
      {loading ? "…" : children}
    </button>
  );
}
