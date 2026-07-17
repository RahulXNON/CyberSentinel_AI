import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Link, useParams } from "react-router-dom";

import {
  api,
  ApiError,
  type Member,
  type Organization,
  type Project,
} from "../api";
import { useAuth } from "../auth";

export default function OrgDetailPage() {
  const { orgId } = useParams<{ orgId: string }>();
  const { user } = useAuth();

  const [org, setOrg] = useState<Organization | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [members, setMembers] = useState<Member[]>([]);
  const [notFound, setNotFound] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [projectName, setProjectName] = useState("");
  const [projectDescription, setProjectDescription] = useState("");
  const [memberEmail, setMemberEmail] = useState("");
  const [memberRole, setMemberRole] = useState("member");
  const [editing, setEditing] = useState<Project | null>(null);

  const reload = useCallback(async () => {
    if (!orgId) return;
    try {
      const [orgData, projectData, memberData] = await Promise.all([
        api.getOrganization(orgId),
        api.listProjects(orgId),
        api.listMembers(orgId),
      ]);
      setOrg(orgData);
      setProjects(projectData);
      setMembers(memberData);
    } catch {
      setNotFound(true);
    }
  }, [orgId]);

  useEffect(() => {
    void reload();
  }, [reload]);

  if (notFound) {
    return (
      <main className="page">
        <div className="empty">
          Organization not found. <Link to="/">Back to organizations</Link>
        </div>
      </main>
    );
  }
  if (!org || !orgId) return <div className="loading">Loading…</div>;

  // Cosmetic only — the API re-checks the role on every write (A01).
  const canWrite = org.role === "owner" || org.role === "admin";

  async function run(action: () => Promise<unknown>) {
    setError(null);
    try {
      await action();
      await reload();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Something went wrong.");
    }
  }

  async function createProject(event: FormEvent) {
    event.preventDefault();
    await run(() => api.createProject(orgId!, projectName, projectDescription));
    setProjectName("");
    setProjectDescription("");
  }

  async function saveProject(event: FormEvent) {
    event.preventDefault();
    if (!editing) return;
    await run(() =>
      api.updateProject(orgId!, editing.id, {
        name: editing.name,
        description: editing.description,
      }),
    );
    setEditing(null);
  }

  async function addMember(event: FormEvent) {
    event.preventDefault();
    await run(() => api.addMember(orgId!, memberEmail, memberRole));
    setMemberEmail("");
  }

  return (
    <main className="page">
      <h1>{org.name}</h1>
      <p className="subtitle">
        Your role: <span className={`badge ${org.role}`}>{org.role}</span>
        {" · "}
        <Link to="/">← all organizations</Link>
      </p>

      {error && <div className="error">{error}</div>}

      <div className="section">
        <div className="section-head">
          <h2>Projects</h2>
        </div>

        {canWrite && (
          <form className="row" onSubmit={createProject}>
            <input
              placeholder="Project name"
              value={projectName}
              onChange={(e) => setProjectName(e.target.value)}
              required
              maxLength={200}
            />
            <input
              placeholder="Description (optional)"
              value={projectDescription}
              onChange={(e) => setProjectDescription(e.target.value)}
              maxLength={2000}
            />
            <button type="submit">Add</button>
          </form>
        )}

        <div className="section" style={{ marginTop: 16 }}>
          {projects.length === 0 ? (
            <div className="empty">No projects yet.</div>
          ) : (
            <div className="grid">
              {projects.map((project) =>
                editing?.id === project.id ? (
                  <form className="card" key={project.id} onSubmit={saveProject}>
                    <label>Name</label>
                    <input
                      value={editing.name}
                      onChange={(e) =>
                        setEditing({ ...editing, name: e.target.value })
                      }
                      required
                      maxLength={200}
                    />
                    <label>Description</label>
                    <input
                      value={editing.description}
                      onChange={(e) =>
                        setEditing({ ...editing, description: e.target.value })
                      }
                      maxLength={2000}
                    />
                    <div className="row" style={{ marginTop: 12 }}>
                      <button type="submit" className="small">
                        Save
                      </button>
                      <button
                        type="button"
                        className="ghost small"
                        onClick={() => setEditing(null)}
                      >
                        Cancel
                      </button>
                    </div>
                  </form>
                ) : (
                  <div className="card" key={project.id}>
                    <h3>{project.name}</h3>
                    <div className="meta">
                      {project.description || "No description"}
                    </div>
                    {canWrite && (
                      <div className="row" style={{ marginTop: 12 }}>
                        <button
                          className="ghost small"
                          onClick={() => setEditing(project)}
                        >
                          Edit
                        </button>
                        <button
                          className="danger small"
                          onClick={() =>
                            run(() => api.deleteProject(orgId, project.id))
                          }
                        >
                          Delete
                        </button>
                      </div>
                    )}
                  </div>
                ),
              )}
            </div>
          )}
        </div>
      </div>

      <div className="section">
        <div className="section-head">
          <h2>Members</h2>
        </div>

        {canWrite && (
          <form className="row" onSubmit={addMember}>
            <input
              type="email"
              placeholder="Registered email address"
              value={memberEmail}
              onChange={(e) => setMemberEmail(e.target.value)}
              required
            />
            <select
              value={memberRole}
              onChange={(e) => setMemberRole(e.target.value)}
              style={{ width: 130 }}
            >
              <option value="member">member</option>
              {org.role === "owner" && <option value="admin">admin</option>}
            </select>
            <button type="submit">Add</button>
          </form>
        )}

        <div style={{ marginTop: 16 }}>
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Email</th>
                <th>Role</th>
                <th></th>
              </tr>
            </thead>
            <tbody>
              {members.map((member) => {
                const isSelf = member.user_id === user?.id;
                const removable =
                  member.role !== "owner" &&
                  (isSelf ||
                    org.role === "owner" ||
                    (org.role === "admin" && member.role === "member"));
                return (
                  <tr key={member.user_id}>
                    <td>
                      {member.full_name}
                      {isSelf && " (you)"}
                    </td>
                    <td>{member.email}</td>
                    <td>
                      <span className={`badge ${member.role}`}>
                        {member.role}
                      </span>
                    </td>
                    <td style={{ textAlign: "right" }}>
                      {removable && (
                        <button
                          className="danger small"
                          onClick={() =>
                            run(() =>
                              api.removeMember(orgId, member.user_id),
                            )
                          }
                        >
                          {isSelf ? "Leave" : "Remove"}
                        </button>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </main>
  );
}
