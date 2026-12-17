import { useState } from "react";
import {
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  PieChart,
  Pie,
} from "recharts";
import {
  Layers,
  Activity,
  CircleCheck,
  TriangleAlert,
  Clock3,
  Server,
  Bot,
  CalendarDays,
} from "lucide-react";
import { useData, levels, type Incident, type Run } from "./api";
import { Header, Wait, More, New, Empty, Badge } from "./ui";
import { RunList } from "./pages";
const colors = ["#fa7185", "#fbad61", "#72a7ff", "#45dbc2"];
const day = (value: string) => new Date(value).toDateString();
export default function Dashboard({
  analytics = false,
}: {
  analytics?: boolean;
}) {
  const incidents = useData<Incident[]>("incidents", true),
    runs = useData<Run[]>("runs", true);
  const [range, setRange] = useState(
    Number(localStorage.getItem("range")) || 14,
  );
  if (!incidents.data || !runs.data)
    return <Wait error={incidents.error || runs.error} />;
  const days = Array.from({ length: range }, (_, index) => {
    const d = new Date();
    d.setDate(d.getDate() - range + index + 1);
    return d;
  });
  const all = incidents.data;
  const items = all.filter((i) =>
    days.some((d) => d.toDateString() === day(i.created)),
  );
  const closed = items.filter((i) => i.resolved);
  const minutes = Math.round(
    closed.reduce(
      (sum, i) => sum + Date.parse(i.resolved!) - Date.parse(i.created),
      0,
    ) /
      closed.length /
      60000,
  );
  const stats = [
    ["Total incidents", items.length, Layers, "#83afff"],
    ["Active", items.length - closed.length, Activity, "#ffaf67"],
    ["Resolved", closed.length, CircleCheck, "#46dac0"],
    [
      "Critical",
      items.filter((i) => i.severity === "Critical").length,
      TriangleAlert,
      "#fa7185",
    ],
    ["Avg. resolution", closed.length ? minutes + "m" : "—", Clock3, "#b59bff"],
  ] as const;
  const series = days.map((d) => ({
    date: d.toLocaleDateString("en-US", { month: "short", day: "numeric" }),
    Detected: all.filter((i) => day(i.created) === d.toDateString()).length,
    Resolved: all.filter(
      (i) => i.resolved && day(i.resolved) === d.toDateString(),
    ).length,
  }));
  const breakdown = levels.map((name, i) => ({
    name,
    value: items.filter((r) => r.severity === name).length,
    fill: colors[i],
  }));
  const services = [...new Set(all.flatMap((i) => i.services))];
  const history = runs.data;
  return (
    <>
      <Header
        title={analytics ? "Analytics" : "Operations dashboard"}
        sub={
          analytics
            ? "Incident volume and resolution activity by day."
            : "Incident activity, investigations and service health."
        }
      >
        <label className="range">
          <CalendarDays />
          <select
            aria-label="Date range"
            value={range}
            onChange={(e) => setRange(+e.target.value)}
          >
            {[7, 14, 30].map((v) => (
              <option key={v} value={v}>
                Last {v} days
              </option>
            ))}
          </select>
        </label>
        {!analytics && <New />}
      </Header>
      <div className="stats">
        {stats.map(([label, value, Icon, color]) => (
          <div className="panel" key={label}>
            <div className="flex items-center gap-2">
              <Icon style={{ color }} />
              {label}
            </div>
            <strong>{value}</strong>
          </div>
        ))}
      </div>
      <div className="columns">
        <section className="panel">
          <div className="between">
            <h2>Incident trends</h2>
            <div className="legend">
              <i />
              Detected
              <i />
              Resolved
            </div>
          </div>
          <div className="chart">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart
                data={series}
                margin={{ top: 12, right: 14, left: -29, bottom: 0 }}
              >
                <defs>
                  {["#36d9c2", "#739fff"].map((fill, i) => (
                    <linearGradient
                      id={"area" + i}
                      key={fill}
                      x1="0"
                      y1="0"
                      x2="0"
                      y2="1"
                    >
                      <stop stopColor={fill} stopOpacity={0.25} />
                      <stop offset="100%" stopColor={fill} stopOpacity={0} />
                    </linearGradient>
                  ))}
                </defs>
                <CartesianGrid
                  vertical={false}
                  stroke="#263248"
                  strokeDasharray="4 5"
                />
                <XAxis
                  dataKey="date"
                  tickMargin={10}
                  minTickGap={18}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  allowDecimals={false}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  contentStyle={{
                    background: "#111b2b",
                    borderColor: "#32425a",
                    borderRadius: 8,
                  }}
                />
                {["Resolved", "Detected"].map((key, i) => (
                  <Area
                    key={key}
                    dataKey={key}
                    type="monotone"
                    stroke={i ? "#36d9c2" : "#739fff"}
                    fill={"url(#area" + (1 - i) + ")"}
                    strokeWidth={2.5}
                    isAnimationActive={false}
                  />
                ))}
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </section>
        <section className="panel">
          <h2>Severity distribution</h2>
          <div className="donut">
            <div>
              <PieChart width={174} height={174}>
                <Pie
                  data={breakdown}
                  dataKey="value"
                  innerRadius={60}
                  outerRadius={80}
                  paddingAngle={3}
                  stroke="none"
                  cornerRadius={3}
                  isAnimationActive={false}
                />
              </PieChart>
              <strong>
                {items.length}
                <p>Incidents</p>
              </strong>
            </div>
            <div className="grow">
              {breakdown.map((b) => (
                <div key={b.name} className="between">
                  <i style={{ background: b.fill }} />
                  {b.name}
                  <b>{b.value}</b>
                </div>
              ))}
            </div>
          </div>
        </section>
        <section className="panel">
          <div className="between">
            <h2>
              {analytics ? "Agent execution status" : "Recent investigations"}
            </h2>
            <More to="/runs" />
          </div>
          {analytics ? (
            ["running", "complete", "failed"].map((s) => (
              <div className="row" key={s}>
                <Bot />
                <Badge value={s} />
                {history.filter((r) => r.status === s).length} investigations
              </div>
            ))
          ) : (
            <RunList items={all} runs={history.slice(0, 5)} />
          )}
        </section>
        <section className="panel">
          <h2>Service health</h2>
          {services.length ? (
            services.map((s) => (
              <div className="row" key={s}>
                <Server />
                <span className="grow">{s}</span>
                <Badge
                  value={
                    all.some((i) => i.services.includes(s) && !i.resolved)
                      ? "Degraded"
                      : "Healthy"
                  }
                />
              </div>
            ))
          ) : (
            <Empty>No services tracked</Empty>
          )}
          <p>Based on open incidents</p>
        </section>
      </div>
      {!analytics && (
        <section className="panel actions">
          <Bot />
          Agent execution{" "}
          {["running", "complete", "failed"].map((s) => (
            <span key={s}>
              {history.filter((r) => r.status === s).length} {s}
            </span>
          ))}
        </section>
      )}
    </>
  );
}
