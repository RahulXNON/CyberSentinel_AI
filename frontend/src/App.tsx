import { Link, Navigate, Route, Routes } from "react-router-dom";

import { useAuth } from "./auth";
import LoginPage from "./pages/LoginPage";
import OrgDetailPage from "./pages/OrgDetailPage";
import OrgsPage from "./pages/OrgsPage";

export default function App() {
  const { user, loading, logout } = useAuth();

  if (loading) return <div className="loading">Loading…</div>;

  if (!user) {
    return (
      <Routes>
        <Route path="*" element={<LoginPage />} />
      </Routes>
    );
  }

  return (
    <>
      <header className="topbar">
        <Link to="/" className="brand">
          <span className="shield">⛨</span>CyberSentinel AI
        </Link>
        <div>
          <span className="who">{user.email}</span>
          <button className="ghost small" onClick={logout}>
            Sign out
          </button>
        </div>
      </header>
      <Routes>
        <Route path="/" element={<OrgsPage />} />
        <Route path="/orgs/:orgId" element={<OrgDetailPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </>
  );
}
