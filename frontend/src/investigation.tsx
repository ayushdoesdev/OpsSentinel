import { toast } from "sonner";
import { useState, useEffect } from "react";
import { Link, NavLink, useParams } from "react-router-dom";
import { ReactFlow, Background, Controls, Position } from "@xyflow/react";
import "@xyflow/react/dist/style.css";
import {
  Download,
  Bot,
  Workflow,
  FileText,
  CheckCircle2,
  LoaderCircle,
  AlertCircle,
  ScanSearch,
} from "lucide-react";
import {
  api,
  useData,
  client,
  code,
  type Run,
  type Incident,
  type Step,
  type Report,
  type Evidence,
} from "./api";
import { Wait, Header, Badge, Button, Empty } from "./ui";
const names = [
  "Supervisor",
  "Log analysis",
  "GitHub",
  "Knowledge",
  "Normalize",
  "Root cause",
  "Verification",
  "Remediation",
  "Postmortem",
  "Expand search",
];
const coords = [
  [320, 0],
  [50, 104],
  [320, 104],
  [590, 104],
  [320, 208],
  [320, 312],
  [320, 416],
  [320, 520],
  [320, 624],
  [590, 416],
];
function Graph({ steps }: { steps: Step[] }) {
  const nodes = names.map((id, i) => {
    const status = steps.findLast((s) => s.agent === id)?.phase || "pending";
    return {
      id,
      data: {
        label: (
          <>
            <b>{id}</b>
            <p>{status}</p>
          </>
        ),
      },
      position: { x: coords[i][0], y: coords[i][1] },
      sourcePosition: i === 9 ? Position.Top : Position.Bottom,
      targetPosition: i === 9 ? Position.Left : Position.Top,
      className: status,
    };
  });
  const edges = [
    [0, 1],
    [0, 2],
    [0, 3],
    [1, 4],
    [2, 4],
    [3, 4],
    [4, 5],
    [5, 6],
    [6, 7],
    [7, 8],
    [6, 9],
    [9, 4],
  ].map(([a, b]) => ({
    id: a + "-" + b,
    source: names[a],
    target: names[b],
    animated: nodes[b].className === "running",
    style: {
      stroke: a === 9 || b === 9 ? "#687995" : "#38b9a9",
      strokeWidth: 2,
    },
  }));
  return (
    <section className="panel">
      <h2>Agent workflow</h2>
      <p>
        One additional retrieval pass is allowed when verification finds no
        support.
      </p>
      <div className="graph">
        <ReactFlow
          fitView
          nodes={nodes}
          edges={edges}
          nodesConnectable={false}
          nodesDraggable={false}
          fitViewOptions={{ padding: 0.07 }}
        >
          <Background />
          <Controls showInteractive={false} />
        </ReactFlow>
      </div>
    </section>
  );
}
function Sources({ items }: { items: Evidence[] }) {
  return (
    <>
      {items.map((e) => (
        <article id={e.id} key={e.id}>
          <b className="cite">{e.id}</b> {e.source}{" "}
          {e.count && e.count > 1 ? " · ×" + e.count : ""}
          <pre>{e.text}</pre>
        </article>
      ))}
    </>
  );
}
function Findings({ result }: { result: Partial<Report> }) {
  return (
    <>
      <h2>
        <ScanSearch />
        Root cause hypotheses
      </h2>
      {result.hypotheses?.length ? (
        result.hypotheses.map((h, i) => (
          <article key={i}>
            <Badge value={h.status || "Pending"} />
            <h3>{h.cause}</h3>
            <p>{h.reason}</p>
            {h.citations.map((id) => (
              <a className="cite" key={id} href={"#" + id}>
                {id}
              </a>
            ))}
          </article>
        ))
      ) : (
        <p>No supported cause identified yet.</p>
      )}
      {result.action && (
        <article>
          <h3>Recommended action</h3>
          {result.action}
          <p>Impact · {result.impact}</p>
          <p>Risk · {result.risk}</p>
        </article>
      )}
    </>
  );
}
function Postmortem({ report, id }: { report: Report; id: string }) {
  const [saving, setSaving] = useState(false);
  async function indexReport() {
    setSaving(true);
    try {
      await api("runs/" + id + "/reference", {});
      client.invalidateQueries({ queryKey: ["documents"] });
      toast.success("Postmortem indexed in knowledge base");
    } catch (error) {
      toast.error((error as Error).message);
    } finally {
      setSaving(false);
    }
  }
  return (
    <section className="panel report stack">
      <div className="between">
        <h2>Postmortem report</h2>
        <Button asChild variant="outline">
          <a href={"/api/runs/" + id + "/pdf"}>
            <Download />
            Download PDF
          </a>
        </Button>
      </div>
      <div className="actions">
        <Button variant="outline" disabled={saving} onClick={indexReport}>
          {saving ? "Indexing…" : "Save to knowledge base"}
        </Button>
        <p>Reuse findings without raw logs or code patches.</p>
      </div>
      <h3>Incident summary</h3>
      <p>{report.summary}</p>
      <b>Affected services · {report.services.join(", ")}</b>
      <Findings result={report} />
      <h3>Contributing factors</h3>
      <p>{report.factors}</p>
      <h3>Preventive actions</h3>
      <p>{report.prevention}</p>
      <h3>Open questions</h3>
      <p>{report.questions}</p>
      <h3>Timeline</h3>
      {report.timeline.map((v, i) => (
        <p className="mono" key={i}>
          {v}
        </p>
      ))}
      <h2>Evidence</h2>
      <Sources items={report.evidence} />
    </section>
  );
}
export function useStream(id: string) {
  const [steps, set] = useState<Step[]>([]);
  const [lost, disconnect] = useState(false);
  useEffect(() => {
    const source = new EventSource("/api/runs/" + id + "/events");
    source.onopen = () => disconnect(false);
    source.onerror = () => disconnect(true);
    source.onmessage = (e) => {
      const event = JSON.parse(e.data);
      set((prev) =>
        prev.some((s) => s.id === event.id) ? prev : [...prev, event],
      );
    };
    source.addEventListener("done", () => {
      source.close();
      client.invalidateQueries({ queryKey: ["runs/" + id] });
      client.invalidateQueries({ queryKey: ["runs"] });
    });
    return () => source.close();
  }, [id]);
  return { steps, lost };
}
export default function Investigation() {
  const { id = "" } = useParams();
  return <Workspace key={id} id={id} />;
}
function Workspace({ id }: { id: string }) {
  const { tab } = useParams();
  const { steps, lost } = useStream(id);
  const { data: run, error } = useData<Run>("runs/" + id, lost);
  if (!run) return <Wait error={error} />;
  return <Content run={run} steps={steps} tab={tab} lost={lost} />;
}
function Content({
  run,
  steps,
  tab,
  lost,
}: {
  run: Run;
  steps: Step[];
  tab?: string;
  lost: boolean;
}) {
  const { data: item, error } = useData<Incident>("incidents/" + run.incident);
  if (!item) return <Wait error={error} />;
  const current = names.filter(
    (n) => steps.findLast((s) => s.agent === n)?.phase === "running",
  );
  const complete = new Set(
    steps.filter((s) => s.phase === "complete").map((s) => s.agent),
  ).size;
  const result: Partial<Report> =
    run.status === "complete"
      ? run.result
      : Object.assign({}, ...steps.map((s) => s.payload));
  const path = "/runs/" + run.id;
  return (
    <>
      <Header
        title={item.title}
        sub={code(item.id) + " · " + item.services.join(", ")}
      >
        <Badge value={item.severity} />
        <Badge value={run.status} />
        <Button asChild variant="outline">
          <Link to={"/incidents/" + item.id}>Incident details</Link>
        </Button>
      </Header>
      <div className="tabs">
        <NavLink end to={path}>
          <Bot />
          Investigation
        </NavLink>
        <NavLink to={path + "/workflow"}>
          <Workflow />
          Agent workflow
        </NavLink>
        {run.status === "complete" && (
          <NavLink to={path + "/report"}>
            <FileText />
            Postmortem
          </NavLink>
        )}
      </div>
      {lost && <p role="alert">Stream interrupted. Reconnecting…</p>}
      {run.status === "failed" && (
        <p role="alert">
          Investigation failed. Check tool events and configuration before
          retrying.
        </p>
      )}
      {tab === "workflow" ? (
        <Graph steps={steps} />
      ) : tab === "report" && run.result.title ? (
        <Postmortem id={run.id} report={run.result} />
      ) : (
        <div className="workspace">
          <section className="panel">
            <div className="between">
              <h2>Agent activity</h2>
              <span>{complete} steps done</span>
            </div>
            <progress
              max={steps.some((s) => s.agent === "Expand search") ? 10 : 9}
              value={complete}
            />
            <p aria-live="polite">
              {run.status === "running" && current.length
                ? current.join(", ")
                : run.status}
            </p>
            {steps
              .filter(
                (s) =>
                  s.phase !== "running" ||
                  (run.status === "running" &&
                    steps.findLast((t) => t.agent === s.agent) === s),
              )
              .map((s) => (
                <div className="row" key={s.id}>
                  {s.phase === "failed" ? (
                    <AlertCircle />
                  ) : s.phase === "complete" ? (
                    <CheckCircle2 />
                  ) : (
                    <LoaderCircle className="animate-spin" />
                  )}
                  <div className="grow">
                    {s.agent}
                    <p>{s.detail}</p>
                  </div>
                  <time>{new Date(s.created).toLocaleTimeString("en-GB")}</time>
                </div>
              ))}
          </section>
          <div>
            <section className="panel">
              <Findings result={result} />
            </section>
            <section className="panel">
              <h2>Evidence · {result.evidence?.length || 0}</h2>
              {result.evidence?.length ? (
                <Sources items={result.evidence} />
              ) : (
                <Empty>
                  {run.status === "running"
                    ? "Waiting for evidence"
                    : "No evidence collected"}
                </Empty>
              )}
            </section>
          </div>
        </div>
      )}
    </>
  );
}
