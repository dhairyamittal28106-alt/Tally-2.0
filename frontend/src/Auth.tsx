import { useState, type FormEvent } from "react";
import { ArrowRight, ShieldCheck } from "lucide-react";
import { post, type Identity } from "./api";
import { ErrorBox } from "./ui";

export default function Auth({
  onLogin,
}: {
  onLogin: (identity: Identity) => void;
}) {
  const [setup, setSetup] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError("");
    const data = Object.fromEntries(new FormData(event.currentTarget));
    try {
      onLogin(
        await post<Identity>(setup ? "/auth/setup" : "/auth/login", {
          ...data,
          demo: data.demo === "on",
        }),
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth">
      <section className="auth-story">
        <div className="brand light">
          <img src="/audit-logo.png" alt="Audit logo" />
          <span>
            audit<span className="brand-dot">.</span>
          </span>
        </div>
        <div>
          <span className="eyebrow gold">
            ACCOUNTING, WITH A NEW PERSPECTIVE
          </span>
          <h1>
            Your business.
            <br />
            Your books.
            <br />
            <em>Your way.</em>
          </h1>
          <p>
            Stay hands-on with your accounts, or let your assistant help. One
            workspace. Always in balance.
          </p>
          <div className="story-pills">
            <span>
              <ShieldCheck size={17} /> Every entry, traceable
            </span>
            <span>
              <img className="brand-symbol small" src="/audit-logo.png" alt="" /> Built for both ways of working
            </span>
          </div>
        </div>
        <small>AUDIT / BUSINESS WORKSPACE</small>
      </section>
      <section className="auth-form">
        <div className="auth-card">
          <span className="eyebrow">LET’S GET TO WORK</span>
          <h2>{setup ? "Make room for your business." : "Welcome back."}</h2>
          <p className="muted">
            {setup
              ? "Create your company and owner account."
              : "Sign in to your accounting workspace."}
          </p>
          <ErrorBox error={error} />
          <form onSubmit={submit}>
            {setup && (
              <>
                <label>
                  Company name
                  <input
                    name="company"
                    required
                    minLength={2}
                    maxLength={160}
                    placeholder="Your business name"
                  />
                </label>
                <label>
                  Your name
                  <input
                    name="name"
                    required
                    minLength={2}
                    maxLength={100}
                    autoComplete="name"
                    placeholder="Full name"
                  />
                </label>
              </>
            )}
            <label>
              Email address
              <input
                name="email"
                type="email"
                required
                autoComplete="email"
                placeholder="you@company.com"
              />
            </label>
            <label>
              Password
              <input
                name="password"
                type="password"
                required
                minLength={setup ? 10 : 1}
                maxLength={128}
                autoComplete={setup ? "new-password" : "current-password"}
                placeholder={setup ? "At least 10 characters" : "Your password"}
              />
            </label>
            {setup && (
              <label className="checkbox">
                <input name="demo" type="checkbox" /> Load clearly labeled
                sample transactions to explore Audit
              </label>
            )}
            <button className="primary full" disabled={busy}>
              {busy ? "Please wait…" : setup ? "Create workspace" : "Sign in"}
              <ArrowRight size={17} />
            </button>
          </form>
          <p className="auth-switch">
            {setup ? "Already have an account?" : "New to Audit?"}{" "}
            <button
              className="text-button"
              onClick={() => {
                setSetup(!setup);
                setError("");
              }}
            >
              {setup ? "Sign in" : "Create a workspace"}
            </button>
          </p>
          <p className="small muted">
            Your books stay in your company workspace. AI actions always come
            back to you for approval.
          </p>
        </div>
      </section>
    </main>
  );
}
