"use client";

import { useState, useEffect, useRef, FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import Script from "next/script";
import { authRequest, googleLogin } from "@/lib/auth";

declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: {
            client_id: string;
            callback: (response: { credential: string }) => void;
          }) => void;
          renderButton: (
            element: HTMLElement,
            options: Record<string, unknown>
          ) => void;
        };
      };
    };
  }
}

const GOOGLE_CLIENT_ID =
  process.env.NEXT_PUBLIC_GOOGLE_CLIENT_ID || "";

export default function LoginPage() {
  const router = useRouter();
  const googleButtonRef = useRef<HTMLDivElement>(null);

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [googleLoading, setGoogleLoading] = useState(false);
  const [googleReady, setGoogleReady] = useState(false);
  const [error, setError] = useState("");

  // =====================================
  // GOOGLE SIGN-IN INITIALIZATION
  // =====================================

  function initializeGoogle() {
    if (!window.google || !GOOGLE_CLIENT_ID || !googleButtonRef.current) {
      return;
    }

    window.google.accounts.id.initialize({
      client_id: GOOGLE_CLIENT_ID,

      callback: async (response) => {
        try {
          setError("");
          setGoogleLoading(true);

          await googleLogin(response.credential);

          router.replace("/");
        } catch (err) {
          setError(
            err instanceof Error
              ? err.message
              : "Google login failed. Please try again."
          );
        } finally {
          setGoogleLoading(false);
        }
      },
    });

    googleButtonRef.current.innerHTML = "";

    window.google.accounts.id.renderButton(
      googleButtonRef.current,
      {
        theme: "filled_black",
        size: "large",
        shape: "pill",
        text: "continue_with",
        width: 340,
        logo_alignment: "left",
      }
    );

    setGoogleReady(true);
  }

  useEffect(() => {
    if (window.google) {
      initializeGoogle();
    }
  }, []);

  // =====================================
  // EMAIL LOGIN
  // =====================================

  async function handleLogin(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    setError("");

    if (!email.trim() || !password) {
      setError("Please enter your email and password.");
      return;
    }

    try {
      setLoading(true);

      await authRequest("/auth/login", {
        email: email.trim(),
        password,
      });

      router.replace("/");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Login failed. Please try again."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="relative flex min-h-screen items-center justify-center overflow-hidden bg-[#070914] px-5 py-12 text-white">

      {/* Google Identity Script */}
      <Script
        src="https://accounts.google.com/gsi/client"
        strategy="afterInteractive"
        onLoad={initializeGoogle}
      />

      {/* Background */}
      <div className="pointer-events-none absolute inset-0 overflow-hidden">
        <div className="absolute -left-40 -top-40 h-[500px] w-[500px] rounded-full bg-blue-600/20 blur-[140px]" />
        <div className="absolute -bottom-40 -right-40 h-[500px] w-[500px] rounded-full bg-purple-600/20 blur-[140px]" />
        <div className="absolute left-1/2 top-1/2 h-[350px] w-[350px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-cyan-500/10 blur-[130px]" />
      </div>

      {/* Grid */}
      <div
        className="pointer-events-none absolute inset-0 opacity-[0.05]"
        style={{
          backgroundImage:
            "linear-gradient(rgba(255,255,255,0.3) 1px, transparent 1px), linear-gradient(90deg, rgba(255,255,255,0.3) 1px, transparent 1px)",
          backgroundSize: "45px 45px",
        }}
      />

      <div className="relative z-10 grid w-full max-w-[1100px] overflow-hidden rounded-[30px] border border-white/10 bg-[#101426]/90 shadow-2xl shadow-black/50 backdrop-blur-xl lg:grid-cols-2">

        {/* LEFT BRANDING */}
        <section className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-[#151d3d] via-[#11152b] to-[#17102c] p-12 lg:flex">

          <div className="absolute -right-20 -top-20 h-72 w-72 rounded-full bg-blue-500/20 blur-[90px]" />
          <div className="absolute -bottom-20 -left-20 h-72 w-72 rounded-full bg-purple-500/20 blur-[90px]" />

          <div className="relative z-10">
            <Link href="/" className="inline-flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 to-purple-600 shadow-lg shadow-blue-500/20">
                <span className="text-2xl font-black">N</span>
              </div>

              <div>
                <h1 className="text-2xl font-bold tracking-[0.15em]">
                  NEXORA
                </h1>
                <p className="text-[10px] tracking-[0.45em] text-blue-300">
                  ARTIFICIAL INTELLIGENCE
                </p>
              </div>
            </Link>
          </div>

          <div className="relative z-10 my-16">
            <div className="mb-6 inline-flex items-center gap-2 rounded-full border border-blue-400/20 bg-blue-400/10 px-4 py-2 text-xs text-blue-300">
              <span className="h-2 w-2 animate-pulse rounded-full bg-green-400" />
              YOUR AI WORKSPACE
            </div>

            <h2 className="text-5xl font-bold leading-[1.15] tracking-tight">
              Welcome
              <br />
              <span className="bg-gradient-to-r from-blue-400 via-cyan-300 to-purple-400 bg-clip-text text-transparent">
                Back.
              </span>
            </h2>

            <p className="mt-6 max-w-md text-base leading-8 text-gray-400">
              Continue your journey with NEXORA AI. Explore ideas,
              create something amazing, and bring your productivity
              to the next level.
            </p>

            <div className="mt-10 grid grid-cols-2 gap-4">
              <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-5">
                <div className="text-2xl">✦</div>
                <h3 className="mt-3 font-semibold">Smart AI</h3>
                <p className="mt-1 text-xs text-gray-400">
                  Intelligent conversations
                </p>
              </div>

              <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-5">
                <div className="text-2xl">⚡</div>
                <h3 className="mt-3 font-semibold">Your Workspace</h3>
                <p className="mt-1 text-xs text-gray-400">
                  Everything in one place
                </p>
              </div>
            </div>
          </div>

          <div className="relative z-10 flex items-center justify-between border-t border-white/10 pt-6 text-xs text-gray-500">
            <span>© 2026 NEXORA AI</span>
            <span>Think Beyond Limits.</span>
          </div>
        </section>

        {/* RIGHT LOGIN FORM */}
        <section className="flex items-center justify-center px-6 py-12 sm:px-12 lg:px-14">

          <div className="w-full max-w-[420px]">

            {/* Mobile Logo */}
            <div className="mb-10 flex justify-center lg:hidden">
              <Link href="/" className="flex items-center gap-3">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-gradient-to-br from-blue-500 to-purple-600">
                  <span className="text-xl font-black">N</span>
                </div>
                <span className="text-2xl font-bold tracking-widest">
                  NEXORA
                </span>
              </Link>
            </div>

            <div className="mb-8">
              <div className="mb-5 inline-flex h-12 w-12 items-center justify-center rounded-2xl border border-blue-400/20 bg-blue-500/10 text-2xl">
                👋
              </div>

              <h2 className="text-3xl font-bold tracking-tight sm:text-4xl">
                Sign in
              </h2>

              <p className="mt-3 text-sm leading-6 text-gray-400">
                Welcome back! Sign in to continue to your NEXORA account.
              </p>
            </div>

            {/* GOOGLE LOGIN */}
            <div className="mb-6">
              <div className="flex min-h-[44px] w-full justify-center">
                <div ref={googleButtonRef} />
              </div>

              {googleLoading && (
                <p className="mt-3 text-center text-xs text-blue-300">
                  Signing in with Google...
                </p>
              )}

              {!GOOGLE_CLIENT_ID && (
                <p className="mt-3 text-center text-xs text-amber-400">
                  Google Sign-In requires Client ID configuration.
                </p>
              )}
            </div>

            {/* DIVIDER */}
            <div className="mb-6 flex items-center gap-4">
              <div className="h-px flex-1 bg-white/10" />
              <span className="text-xs font-medium text-gray-500">
                OR CONTINUE WITH EMAIL
              </span>
              <div className="h-px flex-1 bg-white/10" />
            </div>

            {/* EMAIL LOGIN */}
            <form onSubmit={handleLogin} className="space-y-5">

              <div>
                <label
                  htmlFor="email"
                  className="mb-2 block text-sm font-medium text-gray-300"
                >
                  Email Address
                </label>

                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  placeholder="name@example.com"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full rounded-xl border border-white/10 bg-[#090d1b]/80 px-4 py-4 text-sm text-white outline-none transition placeholder:text-gray-600 focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
                  required
                />
              </div>

              <div>
                <label
                  htmlFor="password"
                  className="mb-2 block text-sm font-medium text-gray-300"
                >
                  Password
                </label>

                <div className="relative">
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    placeholder="Enter your password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    className="w-full rounded-xl border border-white/10 bg-[#090d1b]/80 px-4 py-4 pr-20 text-sm text-white outline-none transition placeholder:text-gray-600 focus:border-blue-500 focus:ring-2 focus:ring-blue-500/20"
                    required
                  />

                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    className="absolute right-4 top-1/2 -translate-y-1/2 text-xs font-medium text-blue-400 hover:text-blue-300"
                  >
                    {showPassword ? "HIDE" : "SHOW"}
                  </button>
                </div>
              </div>

              {error && (
                <div className="rounded-xl border border-red-500/20 bg-red-500/10 px-4 py-3 text-sm text-red-300">
                  {error}
                </div>
              )}

              <button
                type="submit"
                disabled={loading || googleLoading}
                className="group flex w-full items-center justify-center gap-3 rounded-xl bg-gradient-to-r from-blue-600 via-blue-500 to-purple-600 py-4 text-sm font-bold shadow-lg shadow-blue-600/20 transition duration-300 hover:-translate-y-0.5 hover:shadow-xl hover:shadow-blue-600/30 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {loading ? (
                  <>
                    <span className="h-5 w-5 animate-spin rounded-full border-2 border-white/30 border-t-white" />
                    Signing in...
                  </>
                ) : (
                  <>
                    Sign In
                    <span className="transition-transform group-hover:translate-x-1">
                      →
                    </span>
                  </>
                )}
              </button>
            </form>

            {/* SIGNUP */}
            <div className="mt-8 text-center text-sm text-gray-400">
              Don't have an account?{" "}
              <Link
                href="/signup"
                className="font-semibold text-blue-400 transition hover:text-purple-400"
              >
                Create Account
              </Link>
            </div>

            <div className="mt-10 border-t border-white/10 pt-6 text-center">
              <p className="text-[11px] leading-5 text-gray-500">
                By continuing, you agree to use NEXORA AI responsibly.
              </p>

              <p className="mt-3 text-xs font-medium tracking-widest text-gray-600">
                NEXORA AI · THINK BEYOND LIMITS
              </p>
            </div>

          </div>
        </section>
      </div>
    </main>
  );
}