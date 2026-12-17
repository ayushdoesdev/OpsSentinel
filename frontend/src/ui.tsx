import { Activity, Shield, Plus, Inbox, ArrowUpRight } from "lucide-react";
import { Link } from "react-router-dom";
import type { ReactNode } from "react";
import { Button } from "./components/ui/button";
export { Button };
export function Brand() {
  return (
    <strong className="brand">
      <span>
        <Shield size={36} />
        <Activity size={19} />
      </span>
      OpsSentinel
    </strong>
  );
}
export function Header({
  title,
  sub,
  children,
}: {
  title: string;
  sub: string;
  children?: ReactNode;
}) {
  return (
    <header>
      <div>
        <h1>{title}</h1>
        <p>{sub}</p>
      </div>
      <div className="actions">{children}</div>
    </header>
  );
}
export function New() {
  return (
    <Button asChild>
      <Link to="/new">
        <Plus />
        New incident
      </Link>
    </Button>
  );
}
export function Wait({ error }: { error?: Error | null }) {
  return error ? (
    <div role="alert" className="panel">
      {error.message} <button onClick={() => location.reload()}>Retry</button>
    </div>
  ) : (
    <div role="status" className="panel animate-pulse h-40">
      Loading…
    </div>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <Inbox />
      {children}
    </div>
  );
}
export function Badge({ value }: { value: string }) {
  return (
    <span className={"badge " + value}>
      <i />
      {value}
    </span>
  );
}
export function More({ to }: { to: string }) {
  return (
    <Link className="more" to={to}>
      View all <ArrowUpRight size={14} />
    </Link>
  );
}
