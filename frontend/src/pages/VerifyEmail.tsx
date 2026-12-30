import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { apiFetch, errorMessage } from "../api";
import { AuthLayout } from "../components/ui";

export default function VerifyEmail() {
  const [params] = useSearchParams();
  const token = params.get("token");
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  const [message, setMessage] = useState("");

  useEffect(() => {
    if (!token) {
      setStatus("error");
      setMessage("Missing verification token.");
      return;
    }
    (async () => {
      try {
        const resp = await apiFetch(`/auth/verify?token=${encodeURIComponent(token)}`);
        const data = await resp.json();
        if (resp.ok) {
          setStatus("ok");
          setMessage(data.message ?? "Email verified.");
        } else {
          setStatus("error");
          setMessage(errorMessage(data, "Verification failed."));
        }
      } catch {
        setStatus("error");
        setMessage("Could not reach the server.");
      }
    })();
  }, [token]);

  return (
    <AuthLayout title="Email verification">
      {status === "loading" && <p className="text-slate-500">Verifying…</p>}
      {status === "ok" && <p className="text-green-600">{message}</p>}
      {status === "error" && <p className="text-red-600">{message}</p>}
      <p className="mt-6 text-sm text-slate-500 text-center">
        <Link to="/login" className="text-teal-700 hover:underline">
          Go to login
        </Link>
      </p>
    </AuthLayout>
  );
}
