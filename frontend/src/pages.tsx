import { useState, type FormEvent } from "react";
import {
  Link,
  useNavigate,
  useOutletContext,
  useParams,
} from "react-router-dom";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import {
  ArrowRight,
  FileText,
  GitFork,
  Play,
  Search,
  Upload,
  Check,
} from "lucide-react";
import * as Dialog from "@radix-ui/react-dialog";
import { toast } from "sonner";
import {
  api,
  client,
  code,
  date,
  levels,
  useData,
  type Account,
  type Incident,
  type Run,
} from "./api";
import { Badge, Button, Header, New, Wait, Empty } from "./ui";

export function Incidents() {
  const { data, error } = useData<Incident[]>("incidents");
  const [search, setSearch] = useState(""),
    [level, setLevel] = useState(""),
    [status, setStatus] = useState("");
  if (!data) return <Wait error={error} />;
  const rows = data.filter(
    (i) =>
      (!level || i.severity === level) &&
      (!status || (i.resolved ? "Resolved" : "Active") === status) &&
      [i.title, i.description, code(i.id), ...i.services]
        .join(" ")
        .toLowerCase()
        .includes(search.toLowerCase()),
  );
  return (
    <>
      <Header
        title="Incidents"
        sub="Search, triage and investigate service disruptions."
      >
        <New />
      </Header>
      <section className="panel">
        <div className="filters">
          <label className="search">
            <Search />
            <input
              type="search"
              aria-label="Search incidents"
              placeholder="Search incidents or services…"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </label>
          <select
            aria-label="Severity"
            value={level}
            onChange={(e) => setLevel(e.target.value)}
          >
            <option value="">All severities</option>
            {levels.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
          <select
            aria-label="Status"
            value={status}
            onChange={(e) => setStatus(e.target.value)}
          >
            <option value="">All statuses</option>
            <option>Active</option>
            <option>Resolved</option>
          </select>
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                {[
                  "Incident",
                  "Severity",
                  "Service",
                  "Status",
                  "Detected",
                  "",
                ].map((t) => (
                  <th key={t}>{t}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {rows.map((i) => (
                <tr key={i.id}>
                  <td>
                    <Link to={"/incidents/" + i.id}>
                      <p className="mono">{code(i.id)}</p>
                      {i.title}
                    </Link>
                  </td>
                  <td>
                    <Badge value={i.severity} />
                  </td>
                  <td>{i.services.join(", ")}</td>
                  <td>
                    <Badge value={i.resolved ? "Resolved" : "Active"} />
                  </td>
                  <td>{date(i.created)}</td>
                  <td>
                    <Link
                      aria-label={"View " + code(i.id)}
                      to={"/incidents/" + i.id}
                    >
                      <ArrowRight />
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {!rows.length && <Empty>No matching incidents</Empty>}
      </section>
    </>
  );
}
const schema = z.object({
  title: z.string().trim().min(4).max(160),
  description: z.string().trim().min(5).max(5000),
  services: z.string().trim().min(1),
  severity: z.enum(levels),
  repository: z.string(),
  created: z.string(),
});
export function Create() {
  const account = useOutletContext<Account>();
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(schema) });
  const [file, choose] = useState<File>();
  const navigate = useNavigate();
  return (
    <>
      <Header
        title="New incident"
        sub="Record the impact and attach evidence for investigation."
      />
      <form
        className="panel stack narrow"
        onSubmit={handleSubmit(async (input) => {
          const form = new FormData();
          form.set(
            "data",
            JSON.stringify({
              ...input,
              services: input.services.split(",").map((s) => s.trim()),
              created: input.created
                ? new Date(input.created).toISOString()
                : undefined,
            }),
          );
          if (file) form.set("file", file);
          try {
            const row = await api<{ id: string }>("incidents", form);
            client.invalidateQueries();
            toast.success("Incident created");
            navigate("/incidents/" + row.id);
          } catch (e) {
            toast.error((e as Error).message);
          }
        })}
      >
        <label>
          Title
          <input {...register("title")} />
        </label>
        <div className="pair">
          <label>
            Severity
            <select defaultValue="High" {...register("severity")}>
              {levels.map((s) => (
                <option key={s}>{s}</option>
              ))}
            </select>
          </label>
          <label>
            Detected at (local time)
            <input type="datetime-local" {...register("created")} />
          </label>
        </div>
        <label>
          Affected services
          <input
            placeholder="checkout-api, postgres"
            {...register("services")}
          />
        </label>
        <label>
          Description
          <textarea rows={4} {...register("description")} />
        </label>
        <label>
          GitHub repository
          <select {...register("repository")}>
            <option value="">No repository</option>
            {account.repositories.map((repo) => (
              <option key={repo}>{repo}</option>
            ))}
          </select>
        </label>
        <label>
          Application logs · UTF-8, up to 4 MB
          <input type="file" onChange={(e) => choose(e.target.files?.[0])} />
        </label>
        <p>Remove secrets and personal data before uploading.</p>
        {Object.entries(errors).map(([name, err]) => (
          <p role="alert" key={name}>
            {name} — {err.message}
          </p>
        ))}
        <Button disabled={isSubmitting}>Create incident</Button>
      </form>
    </>
  );
}
export function Details() {
  const { id } = useParams();
  const { data: i, error } = useData<Incident>("incidents/" + id);
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  if (!i) return <Wait error={error} />;
  async function act(action: string) {
    setBusy(true);
    try {
      const row = await api<{ id: string }>(
        "incidents/" + id + "/" + action,
        {},
      );
      client.invalidateQueries();
      if (action === "runs") navigate("/runs/" + row.id);
      else toast.success("Incident resolved");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Header title={i.title} sub={code(i.id) + " · " + date(i.created)}>
        {!i.resolved && (
          <Dialog.Root>
            <Dialog.Trigger asChild>
              <Button variant="outline" disabled={busy}>
                <Check />
                Resolve
              </Button>
            </Dialog.Trigger>
            <Dialog.Portal>
              <Dialog.Overlay className="overlay" />
              <Dialog.Content className="modal panel stack">
                <Dialog.Title>Resolve incident?</Dialog.Title>
                <Dialog.Description>
                  This records the resolution time permanently.
                </Dialog.Description>
                <Dialog.Close asChild>
                  <Button onClick={() => act("resolve")}>Mark resolved</Button>
                </Dialog.Close>
                <Dialog.Close asChild>
                  <Button variant="outline">Cancel</Button>
                </Dialog.Close>
              </Dialog.Content>
            </Dialog.Portal>
          </Dialog.Root>
        )}
        <Button disabled={busy} onClick={() => act("runs")}>
          <Play />
          Start investigation
        </Button>
      </Header>
      <section className="panel stack">
        <div className="actions">
          <Badge value={i.severity} />
          <Badge value={i.resolved ? "Resolved" : "Active"} />
          {i.services.join(", ")} · {i.repository || "No repository"}
        </div>
        <p>{i.description}</p>
        <h2>Application logs</h2>
        <pre>{i.logs || "No logs attached"}</pre>
      </section>
      <History incident={id} />
    </>
  );
}
export function RunList({ runs, items }: { runs: Run[]; items: Incident[] }) {
  if (!runs.length) return <Empty>No investigations yet</Empty>;
  return runs.map((run) => {
    const i = items.find((item) => item.id === run.incident);
    return (
      <Link key={run.id} className="row" to={"/runs/" + run.id}>
        <span className={"strip " + i?.severity} />
        <div className="grow">
          {i?.title}
          <p>
            {code(run.incident)} · {i?.services.join(", ")} ·{" "}
            {date(run.created)}
          </p>
        </div>
        <Badge value={run.status} />
        <ArrowRight />
      </Link>
    );
  });
}
export function History({ incident }: { incident?: string }) {
  const runs = useData<Run[]>("runs", true),
    items = useData<Incident[]>("incidents");
  if (!items.data || !runs.data)
    return <Wait error={items.error || runs.error} />;
  return (
    <>
      {!incident && (
        <Header
          title="Investigations"
          sub="Review agent execution and previous reports."
        />
      )}
      <section className="panel">
        <h2>Investigation history</h2>
        <RunList
          runs={runs.data.filter((r) => !incident || r.incident === incident)}
          items={items.data}
        />
      </section>
    </>
  );
}
export function Knowledge() {
  const { data, error, refetch } =
    useData<{ name: string; kind: string; parts: number; id: string }[]>(
      "documents",
    );
  const [busy, setBusy] = useState(false);
  const { demo } = useOutletContext<Account>();
  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    try {
      await api("documents", new FormData(form));
      await refetch();
      form.reset();
      toast.success("Document indexed");
    } catch (e) {
      toast.error((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <>
      <Header
        title="Knowledge base"
        sub={
          demo
            ? "Demo mode uses local keyword matching."
            : "Private documents indexed with Azure embeddings and Pinecone."
        }
      />
      <form className="panel stack" onSubmit={upload}>
        <h2>Add a reference</h2>
        <div className="pair">
          <label>
            Source type
            <select name="kind">
              <option>Runbook</option>
              <option>Documentation</option>
              <option>Postmortem</option>
            </select>
          </label>
          <label>
            PDF, Markdown or TXT · 4 MB
            <input type="file" required accept=".pdf,.md,.txt" name="file" />
          </label>
        </div>
        <Button disabled={busy}>
          <Upload />
          {busy ? "Indexing…" : "Index document"}
        </Button>
      </form>
      <section className="panel">
        <h2>Indexed sources</h2>
        {!data ? (
          <Wait error={error} />
        ) : data.length ? (
          data.map((d) => (
            <div className="row" key={d.id}>
              <FileText />
              {d.name}
              <p>
                {d.kind} · {d.parts} passages
              </p>
            </div>
          ))
        ) : (
          <Empty>Add your first runbook</Empty>
        )}
      </section>
    </>
  );
}
export function Preferences({ github = false }: { github?: boolean }) {
  const user = useOutletContext<Account>();
  if (github)
    return (
      <>
        <Header
          title="GitHub integration"
          sub="Read-only access to commit history, patches and comparisons."
        >
          <New />
        </Header>
        <section className="panel">
          <h2>
            {user.demo ? "Simulated repositories" : "Available repositories"}
          </h2>
          {user.repositories.map((repo) => (
            <div key={repo} className="row">
              <GitFork />
              {repo}
            </div>
          ))}
          <p>
            Select a repository on the new incident form. Administrators manage
            the repository list with GITHUB_REPOS.
          </p>
        </section>
      </>
    );
  return (
    <>
      <Header title="Settings" sub="Account and workspace preferences." />
      <section className="panel stack narrow">
        <h2>{user.email}</h2>
        <p>
          {user.demo
            ? "Demo mode · simulated findings"
            : "Connected mode · external evidence providers"}
        </p>
        <label>
          Default dashboard range
          <select
            defaultValue={localStorage.getItem("range") || 14}
            onChange={(e) => {
              localStorage.setItem("range", e.target.value);
              toast.success("Saved on this device");
            }}
          >
            {[7, 14, 30].map((v) => (
              <option key={v} value={v}>
                {v} days
              </option>
            ))}
          </select>
        </label>
      </section>
    </>
  );
}
