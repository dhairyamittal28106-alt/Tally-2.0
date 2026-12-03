import { useEffect, useState, type FormEvent } from "react";
import { Download, KeyRound, ShieldCheck, Users } from "lucide-react";
import { api, post, today, type Account, type CostCentre, type Identity } from "./api";
import { ErrorBox, Loading, Status } from "./ui";

type SettingsData = Identity & {
  members: { id: string; name: string; email: string; role: string; active: boolean }[];
  input_tokens: number;
  output_tokens: number;
  token_limit: number;
  cost_centres: CostCentre[];
};

export default function Settings({
  identity,
  onChanged,
}: {
  identity: Identity;
  onChanged: () => void;
}) {
  const [data, setData] = useState<SettingsData | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [busy, setBusy] = useState(false);
  const [lockDate, setLockDate] = useState(
    identity.company.locked_through || "",
  );
  const [companyName, setCompanyName] = useState(identity.company.name);
  const [financialYearStart, setFinancialYearStart] = useState(
    identity.company.financial_year_start,
  );
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [costCentreName, setCostCentreName] = useState("");
  const [accountChoices, setAccountChoices] = useState<Account[]>([]);
  const [budgetAccount, setBudgetAccount] = useState("");
  const [budgetStart, setBudgetStart] = useState(today());
  const [budgetEnd, setBudgetEnd] = useState(today());
  const [budgetAmount, setBudgetAmount] = useState("");
  async function load() {
    const value = await api<SettingsData>("/settings");
    const accounts = await api<Account[]>("/accounts");
    setData(value);
    setAccountChoices(accounts.filter((account) => account.kind === "expense"));
    setCompanyName(value.company.name);
    setFinancialYearStart(value.company.financial_year_start);
  }
  useEffect(() => {
    load().catch((e) => setError(e.message));
  }, []);
  async function member(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    const form = event.currentTarget;
    try {
      await post("/settings/members", Object.fromEntries(new FormData(form)));
      form.reset();
      await load();
      setSuccess("Team member created.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function lock() {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await post("/settings/period-lock", { locked_through: lockDate || null });
      await load();
      onChanged();
      setSuccess("Accounting period settings updated.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function saveCompany(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await post("/settings/company", {
        name: companyName,
        financial_year_start: financialYearStart,
      });
      await load();
      onChanged();
      setSuccess("Company settings saved.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function updateMember(memberId: string, role: string, active: boolean) {
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await post(`/settings/members/${memberId}`, { role, active });
      await load();
      setSuccess(active ? "Team member access updated." : "Team member access revoked.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function changePassword(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await post("/settings/password", {
        current_password: currentPassword,
        new_password: newPassword,
      });
      setCurrentPassword("");
      setNewPassword("");
      setSuccess("Password changed. Other active sessions were signed out.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function createCostCentre(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await post("/cost-centres", { name: costCentreName });
      setCostCentreName("");
      await load();
      setSuccess("Cost centre created. It is now available on voucher lines.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function createBudget(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setSuccess("");
    try {
      await post("/budgets", { account_id: budgetAccount, period_start: budgetStart, period_end: budgetEnd, amount: budgetAmount });
      setBudgetAmount("");
      setSuccess("Budget created. Open Reports → Budgets to review variance.");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">MAKE THIS WORKSPACE YOURS</div>
          <h1>Settings</h1>
          <p className="muted">
            Your company, your team, and the controls around your books.
          </p>
        </div>
      </div>
      <ErrorBox error={error} />
      {success && (
        <div className="success" role="status">
          {success}
        </div>
      )}
      {!data ? (
        <Loading />
      ) : (
        <div className="settings-grid">
          <section className="panel settings-card">
            <h2>Cost centres</h2>
            <p className="muted">Track income and expenses by project, department, branch, or client.</p>
            <form onSubmit={createCostCentre}>
              <label>
                New cost centre
                <input value={costCentreName} onChange={(event) => setCostCentreName(event.target.value)} minLength={2} maxLength={120} placeholder="IIT Bombay Project" required />
              </label>
              <button className="primary" disabled={busy}>Create cost centre</button>
            </form>
            {data.cost_centres.length > 0 && <ul className="simple-list">{data.cost_centres.map((centre) => <li key={centre.id}>{centre.name}</li>)}</ul>}
          </section>
          <section className="panel settings-card">
            <h2>Budgets</h2>
            <p className="muted">Set an expense budget and compare it with posted debit movement in Reports.</p>
            <form onSubmit={createBudget}>
              <label>Expense account<select value={budgetAccount} onChange={(event) => setBudgetAccount(event.target.value)} required><option value="">Choose account</option>{accountChoices.map((account) => <option key={account.id} value={account.id}>{account.name}</option>)}</select></label>
              <div className="form-grid"><label>From<input type="date" value={budgetStart} onChange={(event) => setBudgetStart(event.target.value)} required /></label><label>To<input type="date" value={budgetEnd} onChange={(event) => setBudgetEnd(event.target.value)} required /></label></div>
              <label>Amount<input type="number" min="0.01" step="0.01" value={budgetAmount} onChange={(event) => setBudgetAmount(event.target.value)} required /></label>
              <button className="primary" disabled={busy}>Create budget</button>
            </form>
          </section>
          <section className="panel settings-card">
            <h2>
              <KeyRound size={19} /> Sign-in security
            </h2>
            <form onSubmit={changePassword}>
              <label>
                Current password
                <input
                  type="password"
                  value={currentPassword}
                  onChange={(event) => setCurrentPassword(event.target.value)}
                  autoComplete="current-password"
                  required
                />
              </label>
              <label>
                New password
                <input
                  type="password"
                  value={newPassword}
                  onChange={(event) => setNewPassword(event.target.value)}
                  minLength={10}
                  maxLength={128}
                  autoComplete="new-password"
                  required
                />
              </label>
              <p className="form-note">Use at least 10 characters. Changing your password signs out other browsers and devices.</p>
              <button className="primary" disabled={busy}>Change password</button>
            </form>
          </section>
          <section className="panel settings-card">
            <h2>
              <ShieldCheck size={19} /> Company & accounting
            </h2>
            {identity.user.role === "owner" ? (
              <form onSubmit={saveCompany}>
                <label>
                  Company name
                  <input
                    value={companyName}
                    onChange={(event) => setCompanyName(event.target.value)}
                    minLength={2}
                    maxLength={160}
                    required
                  />
                </label>
                <label>
                  Financial year begins
                  <input
                    type="date"
                    value={financialYearStart}
                    max={today()}
                    onChange={(event) => setFinancialYearStart(event.target.value)}
                    required
                  />
                </label>
                <p className="form-note">
                  Entries before this date are rejected. Use the period lock below to protect dates within the active year.
                </p>
                <button className="primary" disabled={busy}>Save company settings</button>
                <p className="small muted">Currency: INR · {data.company.demo ? "Demo workspace" : "Business records"}</p>
              </form>
            ) : (
              <dl>
                <dt>Company</dt>
                <dd>{data.company.name}</dd>
                <dt>Financial year begins</dt>
                <dd>{data.company.financial_year_start}</dd>
                <dt>Currency</dt>
                <dd>INR · Indian rupee</dd>
                <dt>Workspace</dt>
                <dd>{data.company.demo ? "Demo data enabled" : "Business records"}</dd>
              </dl>
            )}
            {identity.user.role === "owner" && (
              <>
                <label>
                  Lock entries through
                  <input
                    type="date"
                    value={lockDate}
                    onChange={(e) => setLockDate(e.target.value)}
                  />
                </label>
                <p className="form-note">
                  Posting on or before this date is blocked. Clear the date to
                  unlock.
                </p>
                <button className="primary" disabled={busy} onClick={lock}>
                  Save period lock
                </button>
              </>
            )}
          </section>
          <section className="panel settings-card">
            <h2>
              <img className="brand-symbol small" src="/audit-logo.png" alt="" /> Assistant connection
            </h2>
            <Status
              value={data.assistant_mode === "cloud" ? "Connected" : "Local"}
            />
            <p>
              {data.assistant_mode === "cloud"
                ? "A cloud model is configured. Prompts and selected records go to the provider when you use the assistant; scanned PDFs are sent for OCR when needed."
                : "No cloud model is configured. Limited local commands are available without token charges."}
            </p>
            <p className="form-note">
              To connect AI, set <code>OPENROUTER_API_KEY</code> and{" "}
              <code>AI_MODEL</code> in the server’s <code>.env</code> file, then
              restart the backend. Never put API keys in the browser.
            </p>
            <div className="usage-grid">
              <div>
                <strong>{data.input_tokens.toLocaleString()}</strong>
                <span>Input tokens</span>
              </div>
              <div>
                <strong>{data.output_tokens.toLocaleString()}</strong>
                <span>Output tokens</span>
              </div>
            </div>
            <p className="small muted">
              Configured lifetime allowance: {data.token_limit.toLocaleString()}{" "}
              tokens per company. Requests already in progress may finish beyond
              the allowance.
            </p>
            <p className="small muted">
              Voice currently uses browser speech recognition, which may send
              audio to the browser provider. Scanned-page OCR uses the
              configured cloud model and adds its token usage here.
            </p>
          </section>
          <section className="panel settings-card full-width">
            <h2>
              <Users size={19} /> People in this workspace
            </h2>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Name</th>
                    <th>Email</th>
                    <th>Role</th>
                    <th>Access</th>
                    {identity.user.role === "owner" && <th>Manage</th>}
                  </tr>
                </thead>
                <tbody>
                  {data.members.map((member) => (
                    <tr key={member.id}>
                      <td>{member.name}</td>
                      <td>{member.email}</td>
                      <td>
                        <Status value={member.role} />
                      </td>
                      <td><Status value={member.active ? "active" : "revoked"} /></td>
                      {identity.user.role === "owner" && (
                        <td>
                          {member.role === "owner" ? (
                            <span className="muted small">Protected owner</span>
                          ) : (
                            <div className="member-actions">
                              <select
                                aria-label={`Role for ${member.name}`}
                                value={member.role}
                                disabled={busy || !member.active}
                                onChange={(event) => updateMember(member.id, event.target.value, member.active)}
                              >
                                <option value="accountant">Accountant</option>
                                <option value="viewer">Viewer</option>
                              </select>
                              <button
                                type="button"
                                className="secondary"
                                disabled={busy}
                                onClick={() => updateMember(member.id, member.role, !member.active)}
                              >
                                {member.active ? "Revoke access" : "Restore access"}
                              </button>
                            </div>
                          )}
                        </td>
                      )}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {identity.user.role === "owner" && (
              <form className="member-form" onSubmit={member}>
                <h3>Add a team member</h3>
                <div className="form-grid">
                  <label>
                    Full name
                    <input name="name" required minLength={2} />
                  </label>
                  <label>
                    Email
                    <input name="email" type="email" required />
                  </label>
                  <label>
                    Initial password
                    <input
                      name="password"
                      type="password"
                      minLength={10}
                      required
                      autoComplete="new-password"
                    />
                  </label>
                  <label>
                    Role
                    <select name="role">
                      <option value="accountant">
                        Accountant · view and post
                      </option>
                      <option value="viewer">Viewer · read only</option>
                    </select>
                  </label>
                </div>
                <button className="primary" disabled={busy}>
                  Create member
                </button>
              </form>
            )}
          </section>
        </div>
      )}
    </>
  );
}

export function Activity({ revision }: { revision: number }) {
  const [rows, setRows] = useState<
    | {
        id: string;
        action: string;
        detail: string;
        user: string;
        created_at: string;
      }[]
    | null
  >(null);
  const [error, setError] = useState("");
  useEffect(() => {
    api<typeof rows>("/audit")
      .then(setRows)
      .catch((e) => setError(e.message));
  }, [revision]);
  function downloadAudit() {
    if (!rows) return;
    const escape = (value: string) => `"${value.replace(/"/g, '""')}"`;
    const content = [
      ["Date", "User", "Action", "Details"],
      ...rows.map((row) => [row.created_at, row.user, row.action, row.detail]),
    ].map((row) => row.map((value) => escape(String(value))).join(",")).join("\n");
    const url = URL.createObjectURL(new Blob([content], { type: "text/csv" }));
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "audit-trail.csv";
    anchor.click();
    URL.revokeObjectURL(url);
  }
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">ACCOUNTABILITY, BUILT IN</div>
          <h1>Audit trail</h1>
          <p className="muted">
            Who did what, and when. Latest 200 recorded actions.
          </p>
        </div>
        <button className="secondary" onClick={downloadAudit} disabled={!rows}>
          <Download size={16} /> Export CSV
        </button>
      </div>
      <ErrorBox error={error} />
      {rows ? (
        <section className="panel">
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Action</th>
                  <th>Details</th>
                  <th>By</th>
                  <th>When</th>
                </tr>
              </thead>
              <tbody>
                {rows.map((row) => (
                  <tr key={row.id}>
                    <td className="strong">{row.action}</td>
                    <td>{row.detail}</td>
                    <td>{row.user}</td>
                    <td className="nowrap">
                      {new Date(row.created_at).toLocaleString("en-IN")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      ) : (
        <Loading />
      )}
    </>
  );
}
