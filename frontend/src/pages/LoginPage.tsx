import { useState } from "react";
import type { FormEvent } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { requestOptions, serializeAuthentication } from "../services/webauthn";
import { api } from "../services/api";

export default function LoginPage() {
  const { user, login, verifyOtp } = useAuth();
  const navigate = useNavigate();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [challenge, setChallenge] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [passkeyMessage, setPasskeyMessage] = useState<string | null>(null);

  if (user) return <Navigate to="/" replace />;

  const handleSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setError(null);
    setLoading(true);
    try {
      if (challenge) {
        await verifyOtp(challenge, code.trim());
        navigate("/", { replace: true });
      } else {
        const nextChallenge = await login(username.trim(), password);
        setChallenge(nextChallenge);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign in failed. Please try again.");
    } finally {
      setLoading(false);
    }
  };

  const handlePasskey = async () => {
    setError(null); setPasskeyMessage(null); setLoading(true);
    try {
      if (!window.PublicKeyCredential) throw new Error("This browser does not support passkeys.");
      if (!username.trim()) throw new Error("Enter your Employee ID before using a passkey.");
      const options = await api.passkeyLoginOptions(username.trim());
      const credential = await navigator.credentials.get({
        publicKey: requestOptions(options as unknown as Parameters<typeof requestOptions>[0]),
      });
      if (!(credential instanceof PublicKeyCredential)) throw new Error("Passkey sign-in was cancelled.");
      const result = await api.verifyPasskeyLogin(options.challenge_token, serializeAuthentication(credential));
      setChallenge(result.challenge);
      setPassword("");
      setPasskeyMessage(result.detail);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Passkey sign-in failed.");
    } finally { setLoading(false); }
  };

  const restartLogin = () => {
    setChallenge(null);
    setCode("");
    setPassword("");
    setError(null);
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 p-6">
      <div className="w-full max-w-md rounded-2xl bg-white p-8 shadow-2xl">
        <div className="mb-6 flex items-center gap-3">
          <span className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-600 font-semibold text-white">
            AT
          </span>
          <div>
            <h1 className="text-xl font-bold text-slate-900">Asset Tracker RSP</h1>
            <p className="text-sm text-slate-500">Sign in to manage assets</p>
          </div>
        </div>

        {error && (
          <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700" role="alert">
            {error}
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          {!challenge ? (
            <>
              <div>
                <label htmlFor="username" className="mb-1 block text-sm font-medium text-slate-700">
                  Employee ID or username
                </label>
                <input
                  id="username"
                  className="input"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  autoComplete="username"
                  placeholder="e.g. RSP-EMP-001"
                  required
                />
              </div>
              <div>
                <label htmlFor="password" className="mb-1 block text-sm font-medium text-slate-700">
                  Password
                </label>
                <input
                  id="password"
                  className="input"
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  autoComplete="current-password"
                  required
                />
              </div>
            </>
          ) : (
            <div>
              <p className="mb-3 text-sm text-slate-600">
                A 6-digit sign-in code has been sent to your registered email address.
              </p>
              <label htmlFor="otp-code" className="mb-1 block text-sm font-medium text-slate-700">
                Email verification code
              </label>
              <input
                id="otp-code"
                className="input"
                type="text"
                inputMode="numeric"
                autoComplete="one-time-code"
                pattern="[0-9]{6}"
                maxLength={6}
                value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, "").slice(0, 6))}
                placeholder="Enter 6-digit code"
                required
              />
            </div>
          )}
          <button type="submit" className="btn-primary w-full" disabled={loading || (Boolean(challenge) && code.length !== 6)}>
            {loading ? "Verifying…" : challenge ? "Verify code and sign in" : "Continue"}
          </button>
          {!challenge && (
            <button type="button" className="btn-secondary w-full" disabled={loading || !username.trim()} onClick={() => void handlePasskey()}>
              {loading ? "Waiting for device…" : "Sign in with passkey"}
            </button>
          )}
          {passkeyMessage && <p className="text-center text-xs text-emerald-700" role="status">{passkeyMessage}</p>}
<p className="text-right text-xs"><a href="/password-reset/" className="font-medium text-blue-700 hover:underline">Forgot password?</a></p>
          {challenge && (
            <button type="button" className="w-full text-sm font-medium text-blue-700 hover:underline" onClick={restartLogin}>
              Back to password sign-in
            </button>
          )}
        </form>

        <p className="mt-5 text-center text-sm text-slate-500">New to Asset Tracker? <a className="font-medium text-blue-600 hover:underline" href="/app/register">Create an account</a></p>
        <p className="mt-6 text-center text-xs text-slate-500">
          The Django web interface is available at{" "}
          <a className="font-medium text-blue-600 hover:underline" href="/login/">
            /login/
          </a>
          . API docs: <a className="font-medium text-blue-600 hover:underline" href="/api/docs/">/api/docs/</a>.
        </p>
      </div>
    </div>
  );
}
