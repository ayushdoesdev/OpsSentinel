import { createRoot } from "react-dom/client";
import { QueryClientProvider } from "@tanstack/react-query";
import {
  BrowserRouter,
  Routes,
  Route,
  NavLink,
  Outlet,
  Link,
  useLocation,
  Navigate,
} from "react-router-dom";
import {
  LayoutDashboard,
  Siren,
  Workflow,
  BookOpen,
  ChartColumn,
  Settings,
  LogOut,
  Menu,
  GitFork,
  ChevronRight,
  X,
  FlaskConical,
} from "lucide-react";
import { useState, lazy, Suspense } from "react";
import { Toaster, toast } from "sonner";
import "@fontsource-variable/inter";
import "./style.css";
import { api, client, useData, type Account } from "./api";
import { Brand, Wait } from "./ui";
import { Auth } from "./auth";
import {
  Incidents,
  Create,
  Details,
  History,
  Knowledge,
  Preferences,
} from "./pages";
const Dashboard = lazy(() => import("./dashboard"));
const Investigation = lazy(() => import("./investigation"));
const links = [
  ["/", "Dashboard", LayoutDashboard],
  ["/incidents", "Incidents", Siren],
  ["/runs", "Investigations", Workflow],
  ["/knowledge", "Knowledge base", BookOpen],
  ["/analytics", "Analytics", ChartColumn],
  ["/github", "GitHub", GitFork],
  ["/settings", "Settings", Settings],
] as const;
function Shell() {
  const [open, setOpen] = useState(false);
  const { data, error } = useData<Account>("me");
  const { pathname } = useLocation();
  if (!data) return <Wait error={error} />;
  const current =
    links.find(
      ([path]) => path === pathname || pathname.startsWith(path + "/"),
    )?.[1] || "New incident";
  async function logout() {
    try {
      await api("logout", {});
      client.clear();
      location.replace("/login");
    } catch (e) {
      toast.error((e as Error).message);
    }
  }
  return (
    <div
      className="shell"
      onKeyDown={(e) => {
        if (e.key === "Escape") setOpen(false);
      }}
    >
      {open && (
        <button
          className="overlay"
          aria-label="Close navigation"
          onClick={() => setOpen(false)}
        />
      )}
      <aside className={open ? "open" : ""}>
        <Brand />
        <nav>
          {links.map(([path, label, Icon], i) => (
            <div key={path}>
              {(i === 0 || i === 5) && (
                <small>{i ? "Configuration" : "Workspace"}</small>
              )}
              <NavLink to={path} onClick={() => setOpen(false)}>
                <Icon />
                {label}
              </NavLink>
            </div>
          ))}
        </nav>
        <div className="profile">
          <span className="avatar">{data.email.slice(0, 2).toUpperCase()}</span>
          <Link to="/settings">
            {data.demo && data.email.startsWith("demo-")
              ? "Demo operator"
              : data.email}
            <p>Personal workspace</p>
          </Link>
          <button aria-label="Sign out" onClick={logout}>
            <LogOut />
          </button>
        </div>
      </aside>
      <div className="top">
        <button
          className="mobile"
          aria-label="Toggle navigation"
          onClick={() => setOpen(!open)}
        >
          {open ? <X /> : <Menu />}
        </button>
        <span>Operations</span>
        <ChevronRight />
        {current}
        {data.demo && (
          <span className="demo">
            <FlaskConical />
            Demo mode
          </span>
        )}
      </div>
      <main>
        <Suspense fallback={<Wait />}>
          <Outlet context={data} />
        </Suspense>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(
  <QueryClientProvider client={client}>
    <BrowserRouter>
      <Routes>
        <Route path="/login" element={<Auth />} />
        <Route path="/register" element={<Auth signup />} />
        <Route element={<Shell />}>
          <Route index element={<Dashboard />} />
          <Route path="analytics" element={<Dashboard analytics />} />
          <Route path="incidents" element={<Incidents />} />
          <Route path="new" element={<Create />} />
          <Route path="incidents/:id" element={<Details />} />
          <Route path="runs" element={<History />} />
          <Route path="runs/:id/:tab?" element={<Investigation />} />
          <Route path="knowledge" element={<Knowledge />} />
          <Route path="github" element={<Preferences github />} />
          <Route path="settings" element={<Preferences />} />
        </Route>
        <Route path="*" element={<Navigate to="/" />} />
      </Routes>
      <Toaster theme="dark" />
    </BrowserRouter>
  </QueryClientProvider>,
);
