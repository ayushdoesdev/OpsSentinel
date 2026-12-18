import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useState } from "react";
import { useNavigate, Link } from "react-router-dom";
import { api, client, useData, type Account } from "./api";
import { Brand, Button } from "./ui";

const credentials = z.object({
  invitation: z.string().optional(),
  email: z.email("Enter a valid email"),
  password: z.string().min(10, "Use at least 10 characters").max(128),
});
export function Auth({ signup = false }: { signup?: boolean }) {
  const {
    register,
    formState: { errors, isSubmitting },
    handleSubmit,
  } = useForm({ resolver: zodResolver(credentials) });
  const { data } = useData<{ demo: boolean }>("config");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();
  async function enter(path: string, input: object) {
    setBusy(true);
    setError("");
    try {
      const account = await api<Account>(path, input);
      client.clear();
      client.setQueryData(["me"], account);
      navigate("/", { replace: true });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <main className="auth">
      <form
        className="panel stack"
        onSubmit={handleSubmit((input) =>
          enter(signup ? "register" : "login", input),
        )}
        noValidate
      >
        <Brand />
        <p>Detect. Investigate. Resolve.</p>
        <h1>{signup ? "Create account" : "Sign in"}</h1>
        <label>
          Email
          <input type="email" autoComplete="email" {...register("email")} />
          {errors.email?.message}
        </label>
        <label>
          Password
          <input
            type="password"
            autoComplete={signup ? "new-password" : "current-password"}
            {...register("password")}
          />
          {errors.password?.message}
        </label>
        {signup && data?.demo === false && (
          <label>
            Invitation code
            <input
              type="password"
              autoComplete="off"
              {...register("invitation")}
            />
          </label>
        )}
        {error && <p role="alert">{error}</p>}
        <Button disabled={busy || isSubmitting}>
          {signup ? "Register" : "Sign in"}
        </Button>
        <Link className="more" to={signup ? "/login" : "/register"}>
          {signup ? "Back to sign in" : "Create an account"}
        </Link>
        {data?.demo && (
          <Button
            type="button"
            disabled={busy}
            variant="outline"
            onClick={() => enter("demo", {})}
          >
            {busy ? "Please wait…" : "Explore demo workspace"}
          </Button>
        )}
      </form>
    </main>
  );
}
