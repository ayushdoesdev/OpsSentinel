import { it, expect, afterEach, vi } from "vitest";
import {
  render,
  screen,
  fireEvent,
  cleanup,
  waitFor,
  act,
  renderHook,
} from "@testing-library/react";
import { MemoryRouter, Routes, Route, Outlet } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { Auth } from "./auth";
import Dashboard from "./dashboard";
import { Create, Incidents } from "./pages";
import { client } from "./api";
import { useStream } from "./investigation";
import type { ReactNode } from "react";

afterEach(() => {
  cleanup();
  client.clear();
  vi.unstubAllGlobals();
});
function view(element: ReactNode) {
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter>
        <Routes>
          <Route element={<Outlet context={{ repositories: [] }} />}>
            <Route path="/" element={element} />
            <Route path="/incidents/:id" element={<p>Opened incident</p>} />
            <Route path="/register" element={<p>Registration</p>} />
          </Route>
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}
function mock(data: unknown) {
  const fetcher = vi.fn(async () => new Response(JSON.stringify(data)));
  vi.stubGlobal("fetch", fetcher);
  return fetcher;
}
it("validates credentials and links to registration", async () => {
  mock({ demo: false });
  view(<Auth />);
  fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
  expect(await screen.findByText(/valid email/)).toBeTruthy();
  fireEvent.click(screen.getByText("Create an account"));
  expect(await screen.findByText("Registration")).toBeTruthy();
});
it("creates an incident and navigates to the result", async () => {
  const fetcher = mock({ id: "123" });
  view(<Create />);
  for (const [label, value] of [
    ["Title", "System failure"],
    ["Affected services", "api,db"],
    ["Description", "Timeout detected"],
  ])
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  fireEvent.click(screen.getByText("Create incident"));
  expect(await screen.findByText("Opened incident")).toBeTruthy();
  expect(fetcher).toHaveBeenCalledWith(
    "/api/incidents",
    expect.objectContaining({ method: "POST" }),
  );
});
it("shows loading and API errors", async () => {
  vi.stubGlobal(
    "fetch",
    async () => new Response('{"detail":"Unavailable"}', { status: 503 }),
  );
  view(<Incidents />);
  expect(screen.getByRole("status")).toBeTruthy();
  expect(await screen.findByRole("alert")).toBeTruthy();
});
it("derives dashboard counts from incident data", async () => {
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe() {}
      disconnect() {}
      unobserve() {}
    },
  );
  vi.stubGlobal(
    "fetch",
    async (url: string) =>
      new Response(
        JSON.stringify(
          url.endsWith("runs")
            ? []
            : [
                {
                  created: new Date().toISOString(),
                  services: ["billing"],
                  severity: "Critical",
                },
              ],
        ),
      ),
  );
  view(<Dashboard />);
  expect(await screen.findByText("billing")).toBeTruthy();
  expect(
    screen.getByText("Total incidents").parentElement?.textContent,
  ).toContain("1");
  expect(screen.getByText("Degraded")).toBeTruthy();
});
it("streams agent updates and ignores repeated SSE events", async () => {
  const streams: Fake[] = [];
  class Fake {
    constructor() {
      streams.push(this);
    }
    onmessage?: (e: { data: string }) => void;
    addEventListener() {}
    close() {}
  }
  vi.stubGlobal("EventSource", Fake);
  const { result } = renderHook(() => useStream("a"));
  act(() => {
    for (const id of [1, 1, 2])
      streams[0].onmessage?.({
        data: JSON.stringify({ id, phase: id === 1 ? "running" : "complete" }),
      });
  });
  await waitFor(() =>
    expect(result.current.steps.map((s) => s.phase)).toEqual([
      "running",
      "complete",
    ]),
  );
});
