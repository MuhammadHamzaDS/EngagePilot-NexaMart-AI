import { zodResolver } from "@hookform/resolvers/zod";
import { Bot, Eye, EyeOff, LoaderCircle, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { useAuth } from "../auth/useAuth";
import { getApiErrorMessage } from "../lib/errors";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address."),
  password: z.string().min(1, "Password is required.").max(128),
});

type LoginFormValues = z.infer<typeof loginSchema>;

export function LoginPage() {
  const { login } = useAuth();
  const [showPassword, setShowPassword] = useState(false);
  const [serverError, setServerError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginFormValues>({
    resolver: zodResolver(loginSchema),
    defaultValues: {
      email: "",
      password: "",
    },
  });

  const onSubmit = async (values: LoginFormValues) => {
    setServerError(null);

    try {
      await login(values);
    } catch (error) {
      setServerError(
        getApiErrorMessage(error, "Login failed. Check your email and password."),
      );
    }
  };

  return (
    <div className="grid min-h-screen bg-slate-950 lg:grid-cols-[1.05fr_0.95fr]">
      <section className="relative hidden overflow-hidden border-r border-white/10 lg:flex lg:flex-col lg:justify-between lg:p-12">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_left,rgba(99,102,241,0.4),transparent_36%),radial-gradient(circle_at_bottom_right,rgba(14,165,233,0.24),transparent_30%)]" />
        <div className="relative">
          <div className="flex items-center gap-3 text-white">
            <span className="flex size-11 items-center justify-center rounded-2xl bg-indigo-500 shadow-xl shadow-indigo-500/20">
              <Bot className="size-6" />
            </span>
            <div>
              <p className="font-semibold">EngagePilot AI</p>
              <p className="text-xs text-slate-400">Your business operations copilot</p>
            </div>
          </div>

          <div className="mt-28 max-w-xl">
            <p className="text-sm font-semibold uppercase tracking-[0.22em] text-indigo-300">
              Connected intelligence
            </p>
            <h1 className="mt-5 text-5xl font-semibold leading-tight tracking-tight text-white">
              Manage customers, knowledge and business actions from one place.
            </h1>
            <p className="mt-6 max-w-lg text-lg leading-8 text-slate-300">
              Connect stores, control agent permissions, review conversations and keep your AI grounded in verified business information.
            </p>
          </div>
        </div>

        <div className="relative flex items-center gap-3 text-sm text-slate-300">
          <ShieldCheck className="size-5 text-emerald-400" />
          Secure owner access with JWT authentication
        </div>
      </section>

      <section className="flex items-center justify-center bg-slate-50 px-5 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <div className="flex items-center gap-3 text-slate-950">
              <span className="flex size-10 items-center justify-center rounded-2xl bg-indigo-600 text-white">
                <Bot className="size-5" />
              </span>
              <span className="font-semibold">EngagePilot AI</span>
            </div>
          </div>

          <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-xl shadow-slate-200/60 sm:p-8">
            <p className="text-sm font-semibold text-indigo-600">Owner dashboard</p>
            <h2 className="mt-2 text-3xl font-semibold tracking-tight text-slate-950">
              Welcome back
            </h2>
            <p className="mt-2 text-sm leading-6 text-slate-600">
              Sign in with the owner account created through the backend bootstrap command.
            </p>

            <form className="mt-8 space-y-5" onSubmit={handleSubmit(onSubmit)}>
              <div>
                <label htmlFor="email" className="text-sm font-medium text-slate-700">
                  Email address
                </label>
                <input
                  id="email"
                  type="email"
                  autoComplete="email"
                  className="mt-2 w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-950 outline-none transition placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                  placeholder="owner@example.com"
                  {...register("email")}
                />
                {errors.email ? (
                  <p className="mt-2 text-sm text-rose-600">{errors.email.message}</p>
                ) : null}
              </div>

              <div>
                <label htmlFor="password" className="text-sm font-medium text-slate-700">
                  Password
                </label>
                <div className="relative mt-2">
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    autoComplete="current-password"
                    className="w-full rounded-2xl border border-slate-200 bg-slate-50 px-4 py-3 pr-12 text-sm text-slate-950 outline-none transition placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:ring-4 focus:ring-indigo-100"
                    placeholder="Enter your password"
                    {...register("password")}
                  />
                  <button
                    type="button"
                    className="absolute inset-y-0 right-0 flex w-12 items-center justify-center text-slate-400 hover:text-slate-700"
                    onClick={() => setShowPassword((current) => !current)}
                    aria-label={showPassword ? "Hide password" : "Show password"}
                  >
                    {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                  </button>
                </div>
                {errors.password ? (
                  <p className="mt-2 text-sm text-rose-600">{errors.password.message}</p>
                ) : null}
              </div>

              {serverError ? (
                <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
                  {serverError}
                </div>
              ) : null}

              <button
                type="submit"
                disabled={isSubmitting}
                className="flex w-full items-center justify-center gap-2 rounded-2xl bg-slate-950 px-4 py-3.5 text-sm font-semibold text-white shadow-lg shadow-slate-950/15 transition hover:bg-indigo-600 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {isSubmitting ? <LoaderCircle className="size-4 animate-spin" /> : null}
                {isSubmitting ? "Signing in..." : "Sign in securely"}
              </button>
            </form>
          </div>
        </div>
      </section>
    </div>
  );
}
