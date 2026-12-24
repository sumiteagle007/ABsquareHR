"use client";

import * as React from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Search } from "lucide-react";
import { apiFetch } from "@/lib/api-client";
import { useAuth } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/app-shell";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";

interface OrgNode {
  id: string;
  emp_code: string;
  name: string;
  designation: string;
  department: string;
  manager_inactive: boolean;
  children: OrgNode[];
}

function nodeMatches(node: OrgNode, query: string): boolean {
  if (!query) return false;
  const haystack = `${node.name} ${node.emp_code} ${node.designation} ${node.department}`.toLowerCase();
  return haystack.includes(query);
}

function subtreeMatches(node: OrgNode, query: string): boolean {
  return nodeMatches(node, query) || node.children.some((child) => subtreeMatches(child, query));
}

function OrgTreeNode({
  node,
  query,
  expanded,
  onToggle,
}: {
  node: OrgNode;
  query: string;
  expanded: Set<string>;
  onToggle: (id: string) => void;
}) {
  const hasChildren = node.children.length > 0;
  const isOpen = expanded.has(node.id) || (query.length > 0 && subtreeMatches(node, query));
  const highlighted = nodeMatches(node, query);

  return (
    <li className="ml-3 border-l border-[var(--karya-border-default)] pl-3">
      <div
        className={`my-1 flex items-start gap-2 rounded-[var(--karya-radius-sm)] px-2 py-2 ${
          highlighted ? "bg-[var(--karya-brand-soft)]" : ""
        }`}
      >
        {hasChildren ? (
          <button
            type="button"
            aria-label={isOpen ? `Collapse ${node.name}` : `Expand ${node.name}`}
            onClick={() => onToggle(node.id)}
            className="mt-0.5 rounded p-0.5 text-[var(--karya-text-muted)] hover:bg-[var(--karya-bg-subtle)]"
          >
            {isOpen ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          </button>
        ) : (
          <span className="inline-block w-5" />
        )}
        <div className="min-w-0">
          <p className="text-[14px] font-medium">
            {node.name}{" "}
            <span className="font-mono text-[12px] text-[var(--karya-text-muted)]">{node.emp_code}</span>
          </p>
          <p className="text-[12px] text-[var(--karya-text-secondary)]">
            {node.designation} • {node.department}
          </p>
          {node.manager_inactive && (
            <p className="text-[12px] text-[var(--karya-warning-fg)]">
              Reporting manager is inactive. Reassign this employee.
            </p>
          )}
        </div>
      </div>
      {hasChildren && isOpen && (
        <ul>
          {node.children.map((child) => (
            <OrgTreeNode
              key={child.id}
              node={child}
              query={query}
              expanded={expanded}
              onToggle={onToggle}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

export default function OrgChartPage() {
  const { token, me } = useAuth();
  const [query, setQuery] = React.useState("");
  const [expanded, setExpanded] = React.useState<Set<string>>(new Set());

  const chartQ = useQuery({
    queryKey: ["employees", "org-chart", me?.tenant_id],
    enabled: Boolean(token),
    queryFn: () => apiFetch<OrgNode[]>("/employees/org-chart", { token }),
  });

  const initialized = React.useRef(false);
  React.useEffect(() => {
    if (!chartQ.data || initialized.current) return;
    initialized.current = true;
    setExpanded(new Set(chartQ.data.map((node) => node.id)));
  }, [chartQ.data]);

  const normalized = query.trim().toLowerCase();

  return (
    <AppShell>
      <div className="space-y-5">
        <div>
          <h1 className="text-[24px] font-semibold tracking-tight">Org Chart</h1>
          <p className="text-[14px] text-[var(--karya-text-secondary)]">
            Who reports to whom, starting from employees with no manager.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <div className="relative min-w-[220px] flex-1 max-w-md">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[var(--karya-text-muted)]" />
            <input
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search name, code, designation, or department"
              aria-label="Search org chart"
              className="h-10 w-full rounded-[var(--karya-radius-sm)] border border-[var(--karya-border-default)] bg-[var(--karya-bg-surface)] pl-9 pr-3 text-[14px]"
            />
          </div>
          <Button
            variant="outline"
            onClick={() => {
              const ids = new Set<string>();
              const walk = (nodes: OrgNode[]) => {
                for (const node of nodes) {
                  ids.add(node.id);
                  walk(node.children);
                }
              };
              walk(chartQ.data ?? []);
              setExpanded(ids);
            }}
          >
            Expand all
          </Button>
          <Button variant="outline" onClick={() => setExpanded(new Set())}>
            Collapse all
          </Button>
        </div>
        <Card className="p-3">
          {chartQ.isLoading ? (
            <p className="p-6 text-center text-[13px] text-[var(--karya-text-muted)]">Loading hierarchy…</p>
          ) : (chartQ.data ?? []).length === 0 ? (
            <p className="p-6 text-center text-[13px] text-[var(--karya-text-muted)]">
              No employees are available to show in the org chart.
            </p>
          ) : (
            <ul>
              {(chartQ.data ?? []).map((node) => (
                <OrgTreeNode
                  key={node.id}
                  node={node}
                  query={normalized}
                  expanded={expanded}
                  onToggle={(id) => {
                    setExpanded((current) => {
                      const next = new Set(current);
                      if (next.has(id)) next.delete(id);
                      else next.add(id);
                      return next;
                    });
                  }}
                />
              ))}
            </ul>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
