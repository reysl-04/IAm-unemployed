import { useAuth } from "../auth/AuthContext";

export default function Dashboard() {
  const { logout } = useAuth();
  return (
    <div className="min-h-screen bg-gray-50 p-8">
      <div className="max-w-3xl mx-auto">
        <div className="flex items-center justify-between mb-8">
          <h1 className="text-2xl font-semibold text-gray-900">Your dashboard</h1>
          <button
            onClick={logout}
            className="text-sm text-gray-500 hover:text-gray-800"
          >
            Log out
          </button>
        </div>
        <p className="text-gray-600">
          You're logged in. Resume upload &amp; job matches coming next.
        </p>
      </div>
    </div>
  );
}
