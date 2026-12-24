import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { apiFetch, errorMessage } from "../api";
import { AuthLayout, Field, SubmitButton } from "../components/ui";

export default function Register() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    setMessage("");

    // Client-side checks only: they catch typos before a round trip. The backend
    // still enforces the 8-character minimum (RegisterRequest), since anyone can
    // call the API without this form. The confirmation never leaves the browser:
    // the server only needs the password once.
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (password !== confirmPassword) {
      setError("Passwords don't match.");
      return;
    }

    setLoading(true);
    try {
      const resp = await apiFetch("/auth/register", {
        method: "POST",
        body: JSON.stringify({ name, email, password }),
      });
      const data = await resp.json();
      if (resp.ok) {
        setMessage(data.message ?? "Account created. Check your email to verify.");
      } else {
        setError(errorMessage(data, "Please check your details."));
      }
    } catch {
      setError("Could not reach the server.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout title="Create your account">
      <form onSubmit={handleSubmit} className="space-y-4">
        <Field label="Name" value={name} onChange={setName} />
        <Field label="Email" type="email" value={email} onChange={setEmail} />
        <Field label="Password" type="password" value={password} onChange={setPassword} />
        <Field
          label="Confirm password"
          type="password"
          value={confirmPassword}
          onChange={setConfirmPassword}
        />
        <SubmitButton loading={loading}>Sign up</SubmitButton>
      </form>
      {message && <p className="mt-4 text-sm text-green-600">{message}</p>}
      {error && <p className="mt-4 text-sm text-red-600">{error}</p>}
      <p className="mt-6 text-sm text-slate-500 text-center">
        Already have an account?{" "}
        <Link to="/login" className="text-teal-700 hover:underline">
          Log in
        </Link>
      </p>
    </AuthLayout>
  );
}
