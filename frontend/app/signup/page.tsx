"use client";

import { useState, type FormEvent } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { API_BASE } from "@/lib/auth";

export default function SignupPage() {
  const router = useRouter();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  async function handleSignup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSuccess("");

    const cleanName = name.trim();
    const cleanEmail = email.trim().toLowerCase();

    if (cleanName.length < 2) {
      setError("Please enter your full name.");
      return;
    }

    if (password.length < 8) {
      setError("Password must be at least 8 characters long.");
      return;
    }

    if (password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setLoading(true);

    try {
      const response = await fetch(`${API_BASE}/auth/signup`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          name: cleanName,
          full_name: cleanName,
          email: cleanEmail,
          password,
        }),
      });

      const data = await response.json().catch(() => ({}));

      if (!response.ok) {
        const detail = data.detail;

        throw new Error(
          typeof detail === "string"
            ? detail
            : Array.isArray(detail)
              ? detail
                  .map((item: { msg?: string }) => item.msg)
                  .filter(Boolean)
                  .join(", ")
              : data.message || "Unable to create your account."
        );
      }

      setSuccess(
        "Account created successfully! Redirecting to sign in..."
      );

      window.setTimeout(() => {
        router.push("/login");
      }, 900);

    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Something went wrong. Please try again."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="relative min-h-screen overflow-hidden bg-[#070910] text-white selection:bg-blue-500/30">

      {/* Background */}
      <div aria-hidden className="pointer-events-none absolute inset-0">
        <div className="absolute -left-40 -top-40 h-[30rem] w-[30rem] rounded-full bg-blue-600/20 blur-[130px]" />

        <div className="absolute -bottom-48 -right-32 h-[34rem] w-[34rem] rounded-full bg-violet-600/15 blur-[140px]" />

        <div className="absolute inset-0 opacity-[0.12] [background-image:linear-gradient(rgba(148,163,184,.16)_1px,transparent_1px),linear-gradient(90deg,rgba(148,163,184,.16)_1px,transparent_1px)] [background-size:56px_56px]" />
      </div>

      {/* Header */}
      <header className="relative z-10 mx-auto flex w-full max-w-7xl items-center justify-between px-6 py-6 sm:px-10">

        <Link href="/signup" className="inline-flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl border border-blue-400/30 bg-blue-500/15 text-lg font-black text-blue-300">
            N
          </span>

          <span className="text-lg font-bold tracking-[0.18em]">
            NEXORA<span className="text-blue-400"> AI</span>
          </span>
        </Link>

        <div className="text-sm text-slate-400">
          Already a member?{" "}
          <Link
            href="/login"
            className="font-semibold text-blue-300 hover:text-blue-200"
          >
            Sign in
          </Link>
        </div>

      </header>

      {/* Main Section */}
      <section className="relative z-10 mx-auto grid min-h-[calc(100vh-96px)] w-full max-w-7xl items-center gap-10 px-6 pb-12 pt-4 sm:px-10 lg:grid-cols-[1.02fr_.98fr] lg:gap-16">

        {/* Left Branding */}
        <div className="hidden max-w-xl lg:block">

          <div className="mb-8 inline-flex items-center gap-2 rounded-full border border-blue-400/20 bg-blue-400/[0.08] px-4 py-2 text-xs font-medium tracking-wide text-blue-200">
            <span className="h-2 w-2 rounded-full bg-emerald-400" />
            YOUR NEXT-GEN AI WORKSPACE
          </div>

          <h1 className="text-5xl font-semibold leading-[1.12] tracking-tight xl:text-6xl">
            Think bigger.
            <br />
            Create faster.
            <br />
            <span className="bg-gradient-to-r from-blue-300 via-cyan-300 to-violet-300 bg-clip-text text-transparent">
              Go beyond.
            </span>
          </h1>

          <p className="mt-7 max-w-lg text-lg leading-8 text-slate-400">
            One intelligent workspace for ideas, research, creativity, and getting things done.
          </p>

          <div className="mt-12 space-y-5">

            {[
              ["✦", "AI conversations", "Explore ideas and get thoughtful answers."],
              ["⌕", "Research & discovery", "Find insights and make sense of information."],
              ["◇", "Your connected workspace", "Bring your tools and files together."],
            ].map(([icon, title, description]) => (
              <div key={title} className="flex items-start gap-4">

                <div className="grid h-10 w-10 shrink-0 place-items-center rounded-xl border border-white/10 bg-white/[0.04] text-lg text-blue-300">
                  {icon}
                </div>

                <div>
                  <h3 className="text-sm font-semibold text-slate-200">
                    {title}
                  </h3>

                  <p className="mt-1 text-sm text-slate-500">
                    {description}
                  </p>
                </div>

              </div>
            ))}

          </div>

          <div className="mt-14 flex items-center gap-3 text-xs text-slate-600">
            <span className="h-px w-10 bg-slate-700" />
            BUILT TO HELP YOU MOVE FORWARD
          </div>

        </div>

        {/* Signup Card */}
        <div className="mx-auto w-full max-w-[510px]">

          <div className="rounded-[28px] border border-white/[0.11] bg-[#101522]/90 p-6 shadow-[0_28px_100px_rgba(0,0,0,.5)] backdrop-blur-2xl sm:p-9">

            <div className="mb-8">

              <div className="mb-5 inline-grid h-12 w-12 place-items-center rounded-2xl border border-blue-400/20 bg-gradient-to-br from-blue-500/20 to-violet-500/20 text-xl font-black text-blue-200 lg:hidden">
                N
              </div>

              <p className="text-xs font-semibold uppercase tracking-[0.22em] text-blue-300">
                Get started for free
              </p>

              <h2 className="mt-3 text-3xl font-semibold tracking-tight">
                Create your account
              </h2>

              <p className="mt-2 text-sm leading-6 text-slate-400">
                Join NEXORA AI and bring your ideas to life.
              </p>

            </div>

            {/* Form */}
            <form onSubmit={handleSignup} className="space-y-5">

              {/* Full Name */}
              <div>
                <label
                  htmlFor="full-name"
                  className="mb-2 block text-sm font-medium text-slate-300"
                >
                  Full name
                </label>

                <input
                  id="full-name"
                  autoComplete="name"
                  required
                  minLength={2}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Enter your full name"
                  className="h-12 w-full rounded-xl border border-white/10 bg-[#090e19] px-4 text-sm text-white outline-none transition placeholder:text-slate-600 hover:border-white/20 focus:border-blue-400/70 focus:ring-4 focus:ring-blue-500/10"
                />
              </div>

              {/* Email */}
              <div>
                <label
                  htmlFor="email"
                  className="mb-2 block text-sm font-medium text-slate-300"
                >
                  Email address
                </label>

                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="h-12 w-full rounded-xl border border-white/10 bg-[#090e19] px-4 text-sm text-white outline-none transition placeholder:text-slate-600 hover:border-white/20 focus:border-blue-400/70 focus:ring-4 focus:ring-blue-500/10"
                />
              </div>

              {/* Password */}
              <div>
                <label
                  htmlFor="password"
                  className="mb-2 block text-sm font-medium text-slate-300"
                >
                  Password
                </label>

                <div className="relative">
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="new-password"
                    required
                    minLength={8}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Create a strong password"
                    className="h-12 w-full rounded-xl border border-white/10 bg-[#090e19] px-4 pr-16 text-sm text-white outline-none transition placeholder:text-slate-600 hover:border-white/20 focus:border-blue-400/70 focus:ring-4 focus:ring-blue-500/10"
                  />

                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute inset-y-0 right-3 text-xs font-semibold text-slate-500 hover:text-blue-300"
                  >
                    {showPassword ? "Hide" : "Show"}
                  </button>
                </div>

                <p className="mt-2 text-xs text-slate-600">
                  Use at least 8 characters.
                </p>
              </div>

              {/* Confirm Password */}
              <div>
                <label
                  htmlFor="confirm-password"
                  className="mb-2 block text-sm font-medium text-slate-300"
                >
                  Confirm password
                </label>

                <div className="relative">
                  <input
                    id="confirm-password"
                    type={showConfirmPassword ? "text" : "password"}
                    autoComplete="new-password"
                    required
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Enter your password again"
                    className="h-12 w-full rounded-xl border border-white/10 bg-[#090e19] px-4 pr-16 text-sm text-white outline-none transition placeholder:text-slate-600 hover:border-white/20 focus:border-blue-400/70 focus:ring-4 focus:ring-blue-500/10"
                  />

                  <button
                    type="button"
                    onClick={() => setShowConfirmPassword(!showConfirmPassword)}
                    className="absolute inset-y-0 right-3 text-xs font-semibold text-slate-500 hover:text-blue-300"
                  >
                    {showConfirmPassword ? "Hide" : "Show"}
                  </button>
                </div>
              </div>

              {/* Messages */}
              {error && (
                <div
                  role="alert"
                  className="rounded-xl border border-rose-400/20 bg-rose-500/10 px-4 py-3 text-sm text-rose-300"
                >
                  {error}
                </div>
              )}

              {success && (
                <div
                  role="status"
                  className="rounded-xl border border-emerald-400/20 bg-emerald-500/10 px-4 py-3 text-sm text-emerald-300"
                >
                  {success}
                </div>
              )}

              {/* Submit */}
              <button
                type="submit"
                disabled={loading}
                className="group flex h-12 w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-indigo-600 px-5 text-sm font-semibold text-white shadow-lg shadow-blue-950/40 transition hover:from-blue-500 hover:to-indigo-500 focus:outline-none focus:ring-4 focus:ring-blue-500/25 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? (
                  <>
                    <span className="h-4 w-4 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                    Creating account…
                  </>
                ) : (
                  <>
                    Create account
                    <span className="transition group-hover:translate-x-1">
                      →
                    </span>
                  </>
                )}
              </button>

            </form>

            {/* Footer */}
            <div className="my-6 flex items-center gap-3">
              <div className="h-px flex-1 bg-white/10" />

              <span className="text-[11px] uppercase tracking-[0.16em] text-slate-600">
                Secure account access
              </span>

              <div className="h-px flex-1 bg-white/10" />
            </div>

            <p className="text-center text-sm text-slate-500">
              Already have an account?{" "}
              <Link
                href="/login"
                className="font-semibold text-blue-300 hover:text-blue-200"
              >
                Sign in
              </Link>
            </p>

          </div>

          <p className="mt-5 text-center text-xs text-slate-600">
            © 2026 NEXORA AI. All rights reserved.
          </p>

        </div>

      </section>

    </main>
  );
}