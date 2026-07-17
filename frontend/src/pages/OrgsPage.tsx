import { useEffect, useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";

import { api, ApiError, type Organization } from "../api";

export default function OrgsPage() {
  const navigate = useNavigate();
  const [orgs, setOrgs] = useState<Organization[] | null>(null);
  const [name, setName] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.listOrganizations().then(setOrgs).catch(() => setOrgs([]));
  }, []);

  async function createOrg(event: FormEvent) {
    event.preventDefault();
    setError(null);
    setBusy(true);
    try {
      const org = await api.createOrganization(name);
      setOrgs([...(orgs ?? []), org]);
      setName("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
    } finally {
      setBusy(false);
    }
  }

  if (orgs === null) return <div className="loading">Loading…</div>;

  return (
    <main className="page">
      <h1>Organizations</h1>
      <p className="subtitle">
        Each organization is an isolated tenant — its projects and members are
        invisible to outsiders.
      </p>

      <form className="row" onSubmit={createOrg}>
        <input
          placeholder="New organization name"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
          maxLength={200}
        />
        <button type="submit" disabled={busy}>
          Create
        </button>
      </form>
      {error && <div className="error">{error}</div>}

      <div className="section">
        {orgs.length === 0 ? (
          <div className="empty">
            No organizations yet. Create one above — you will become its owner.
          </div>
        ) : (
          <div className="grid">
            {orgs.map((org) => (
              <div
                key={org.id}
                className="card clickable"
                onClick={() => navigate(`/orgs/${org.id}`)}
              >
                <h3>{org.name}</h3>
                <div className="meta">
                  <span className={`badge ${org.role}`}>{org.role}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </main>
  );
}
