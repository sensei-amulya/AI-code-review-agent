import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { useLocation, useNavigate } from "react-router-dom";
import { API_URL } from "../api/report";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState } from "../components/ui/EmptyState";
import { IconGraph, IconSearch, IconShield } from "../components/ui/Icons";
import { SkeletonBlock } from "../components/ui/Skeleton";

const NODE_COLORS = {
  Repository: "#145343",
  Project: "#1E6F5C",
  File: "#3E3D39",
  Class: "#52514D",
  Function: "#7A7770",
  Method: "#7A7770",
  Interface: "#A6A29A",
  Module: "#A6A29A",
  Library: "#9C9890",
  Issue: "#991B1B",
};

const FILTER_TYPES = [
  { id: "ALL", label: "All" },
  { id: "File", label: "Files" },
  { id: "Class", label: "Classes" },
  { id: "Function", label: "Functions" },
  { id: "Library", label: "Libraries" },
  { id: "Issue", label: "Issues" },
];

export default function KnowledgeGraph() {
  const location = useLocation();
  const navigate = useNavigate();
  const containerRef = useRef(null);

  const routeRepoId = location.state?.repoId || null;
  const focusFile = location.state?.focusFile || "";
  const repoId = routeRepoId || localStorage.getItem("repo_id");

  const [graph, setGraph] = useState({ nodes: [], links: [] });
  const [loading, setLoading] = useState(() => Boolean(repoId));
  const [error, setError] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [searchQuery, setSearchQuery] = useState(() => focusFile);
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [dimensions, setDimensions] = useState({ width: 800, height: 560 });

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const updateSize = () => {
      if (!el) return;
      const w = el.clientWidth;
      const h = el.clientHeight;
      if (w > 0 && h > 0) {
        setDimensions((prev) => (prev.width === w && prev.height === h ? prev : { width: w, height: h }));
      }
    };

    updateSize();
    if (typeof ResizeObserver !== "undefined") {
      const observer = new ResizeObserver(updateSize);
      observer.observe(el);
      return () => observer.disconnect();
    }
    window.addEventListener("resize", updateSize);
    return () => window.removeEventListener("resize", updateSize);
  }, [graph.nodes.length, loading]);

  const fetchGraph = useCallback(async (targetRepoId) => {
    if (!targetRepoId) {
      setLoading(false);
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`${API_URL}/repository/${targetRepoId}/graph`);
      const data = await response.json().catch(() => ({}));
      if (!response.ok || data.success === false) {
        throw new Error(data.message || data.error || `Failed to load graph (${response.status})`);
      }
      setGraph(data.graph || { nodes: [], links: [] });
    } catch (err) {
      setError(err?.message || "Unable to load knowledge graph.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!repoId) return;
    let cancelled = false;
    (async () => {
      try {
        const response = await fetch(`${API_URL}/repository/${repoId}/graph`);
        const data = await response.json().catch(() => ({}));
        if (!response.ok || data.success === false) {
          throw new Error(data.message || data.error || `Failed to load graph (${response.status})`);
        }
        if (!cancelled) {
          const loadedGraph = data.graph || { nodes: [], links: [] };
          setGraph(loadedGraph);
          setError(null);
          if (focusFile && Array.isArray(loadedGraph.nodes)) {
            const target = loadedGraph.nodes.find(
              (n) =>
                n.type === "File" &&
                (n.properties?.path === focusFile ||
                  n.label === focusFile ||
                  String(n.properties?.path || "").endsWith(focusFile))
            );
            if (target) {
              setSelectedNode({ ...target, children: [] });
            }
          }
        }
      } catch (err) {
        if (!cancelled) setError(err?.message || "Unable to load knowledge graph.");
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [repoId, focusFile]);

  const filteredGraph = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q && typeFilter === "ALL") return graph;

    const visibleNodes = graph.nodes.filter((n) => {
      const matchesType =
        typeFilter === "ALL" ||
        n.type === typeFilter ||
        (typeFilter === "Function" && n.type === "Method") ||
        n.type === "Repository";
      const matchesQuery =
        !q ||
        (n.label || "").toLowerCase().includes(q) ||
        (n.properties?.path || "").toLowerCase().includes(q);
      return matchesType && matchesQuery;
    });

    const visibleIds = new Set(visibleNodes.map((n) => n.id));
    const visibleLinks = graph.links.filter((l) => {
      const src = typeof l.source === "object" ? l.source.id : l.source;
      const tgt = typeof l.target === "object" ? l.target.id : l.target;
      return visibleIds.has(src) && visibleIds.has(tgt);
    });

    return { nodes: visibleNodes, links: visibleLinks };
  }, [graph, searchQuery, typeFilter]);

  const inspectNode = async (node) => {
    try {
      const response = await fetch(`${API_URL}/node/${encodeURIComponent(node.id)}`);
      const data = await response.json().catch(() => ({}));
      if (response.ok && data.success && data.details) {
        setSelectedNode(data.details);
        return;
      }
    } catch {
      // Fallback to inline properties
    }
    setSelectedNode({
      type: node.type,
      properties: node.properties || { label: node.label },
      children: [],
    });
  };

  function nodeColor(node) {
    return NODE_COLORS[node.type] || "#7A7770";
  }

  if (loading) {
    return (
      <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-6 sm:px-6">
        <div className="mx-auto max-w-7xl space-y-4">
          <SkeletonBlock className="h-6 w-48" />
          <div className="grid gap-4 lg:grid-cols-12">
            <Card className="h-[68vh] p-4 lg:col-span-9">
              <SkeletonBlock className="h-full w-full" />
            </Card>
            <Card className="h-[68vh] p-4 lg:col-span-3 space-y-3">
              <SkeletonBlock className="h-4 w-28" />
              <SkeletonBlock className="h-20 w-full" />
              <SkeletonBlock className="h-32 w-full" />
            </Card>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-53px)] bg-[var(--bg-canvas)] px-4 py-5 sm:px-6">
      <div className="mx-auto max-w-7xl space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-lg font-bold tracking-tight text-[var(--text-primary)]">
              Knowledge Graph
            </h1>
            <p className="font-mono text-xs text-[var(--text-muted)] tabular-nums">
              {filteredGraph.nodes.length} nodes · {filteredGraph.links.length} relationships
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="relative">
              <IconSearch className="pointer-events-none absolute left-2.5 top-1/2 -translate-y-1/2 text-[var(--text-muted)]" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Filter nodes..."
                aria-label="Filter graph nodes"
                className="w-44 rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-surface)] py-1.5 pl-8 pr-2.5 text-xs text-[var(--text-primary)] placeholder:text-[var(--text-muted)] focus:border-[var(--accent-primary)] focus:outline-none"
              />
            </div>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => navigate("/report", { state: repoId ? { repoId } : undefined })}
            >
              <IconShield className="h-3.5 w-3.5" />
              View Report
            </Button>
          </div>
        </div>

        {graph.nodes.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            {FILTER_TYPES.map((ft) => (
              <button
                key={ft.id}
                type="button"
                onClick={() => setTypeFilter(ft.id)}
                className={`cursor-pointer rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                  typeFilter === ft.id
                    ? "bg-[var(--accent-primary)] text-white"
                    : "border border-[var(--border-subtle)] bg-[var(--bg-surface)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {ft.label}
              </button>
            ))}
          </div>
        )}

        {!repoId ? (
          <EmptyState
            icon={<IconGraph className="h-5 w-5" />}
            title="No repository selected"
            description="Upload a ZIP archive or clone a GitHub repository to explore its code structure graph."
            actions={<Button onClick={() => navigate("/upload")}>Upload Repository</Button>}
          />
        ) : error ? (
          <EmptyState
            icon={<IconGraph className="h-5 w-5" />}
            title="Unable to load knowledge graph"
            description={error}
            actions={
              <>
                <Button onClick={() => fetchGraph(repoId)}>Retry</Button>
                <Button variant="secondary" onClick={() => navigate("/upload")}>
                  Upload Repository
                </Button>
              </>
            }
          />
        ) : graph.nodes.length === 0 ? (
          <EmptyState
            icon={<IconGraph className="h-5 w-5" />}
            title="No graph data available"
            description="This repository does not have any indexed nodes yet."
            actions={<Button onClick={() => navigate("/upload")}>Upload Repository</Button>}
          />
        ) : (
          <div className="flex h-[74vh] flex-col gap-3.5 lg:flex-row">
            <Card ref={containerRef} className="min-h-[380px] min-w-0 flex-1 overflow-hidden">
              <ForceGraph2D
                width={dimensions.width}
                height={dimensions.height}
                graphData={filteredGraph}
                nodeLabel="label"
                nodeColor={nodeColor}
                d3VelocityDecay={0.45}
                d3AlphaDecay={0.03}
                cooldownTicks={250}
                nodeRelSize={5}
                linkColor={() => "#E5E2DA"}
                linkWidth={0.9}
                onNodeClick={inspectNode}
                nodeCanvasObject={(node, ctx, globalScale) => {
                  let radius = 4;
                  if (node.type === "Repository") radius = 10;
                  else if (node.type === "File") radius = 6.5;
                  else if (node.type === "Class" || node.type === "Interface") radius = 5.5;

                  ctx.beginPath();
                  ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI);
                  ctx.fillStyle = nodeColor(node);
                  ctx.fill();

                  if (globalScale > 1.55) {
                    const fontSize = 11 / globalScale;
                    ctx.font = `${fontSize}px "Plus Jakarta Sans", sans-serif`;
                    ctx.fillStyle = "#171716";
                    ctx.fillText(node.label, node.x + radius + 3, node.y + 3);
                  }
                }}
              />
            </Card>

            <Card className="w-full shrink-0 overflow-y-auto p-4 lg:w-80">
              <h2 className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                Node Details
              </h2>

              {selectedNode ? (
                <div className="space-y-3 text-xs">
                  <div>
                    <div className="break-all text-sm font-semibold text-[var(--text-primary)]">
                      {selectedNode.properties?.name ||
                        selectedNode.properties?.path ||
                        selectedNode.properties?.id ||
                        "Node"}
                    </div>
                    <div className="flex flex-wrap items-center gap-2 mt-1.5">
                      <Badge tone="accent">{selectedNode.type}</Badge>
                      {selectedNode.type === "Issue" && (
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() =>
                            navigate("/report", {
                              state: {
                                repoId,
                                highlightFile: selectedNode.properties?.file || "",
                                highlightRule: selectedNode.properties?.rule || "",
                              },
                            })
                          }
                        >
                          View in Report →
                        </Button>
                      )}
                    </div>
                  </div>

                  <div className="space-y-1 border-t border-[var(--border-subtle)] pt-2.5">
                    <div className="mb-1 font-semibold text-[var(--text-primary)]">Properties</div>
                    {Object.entries(selectedNode.properties || {}).map(([key, value]) => (
                      <div key={key} className="break-all text-[var(--text-secondary)]">
                        <span className="font-mono text-[11px] text-[var(--text-muted)]">{key}:</span>{" "}
                        {String(value)}
                      </div>
                    ))}
                  </div>

                  {selectedNode.children && selectedNode.children.length > 0 && (
                    <div className="space-y-1.5 border-t border-[var(--border-subtle)] pt-2.5">
                      <div className="font-semibold text-[var(--text-primary)]">
                        Connected ({selectedNode.children.length})
                      </div>
                      {selectedNode.children.slice(0, 20).map((child, index) => (
                        <div
                          key={index}
                          className="rounded-lg border border-[var(--border-subtle)] bg-[var(--bg-canvas)] p-2"
                        >
                          <div className="font-mono text-[10px] text-[var(--text-muted)]">
                            {child.relationship} · {child.target?.join(", ")}
                          </div>
                          <div className="truncate font-medium text-[var(--text-primary)]">
                            {child.properties?.name ||
                              child.properties?.path ||
                              child.properties?.rule ||
                              "Node"}
                          </div>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              ) : (
                <p className="text-xs leading-relaxed text-[var(--text-muted)]">
                  Click any node in the graph to inspect its properties and cross-file connections.
                </p>
              )}

              <div className="mt-4 border-t border-[var(--border-subtle)] pt-3">
                <div className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  Legend
                </div>
                <div className="grid grid-cols-2 gap-1.5 text-xs text-[var(--text-secondary)]">
                  {[
                    ["Repository", "#145343"],
                    ["File", "#3E3D39"],
                    ["Class", "#52514D"],
                    ["Function / Method", "#7A7770"],
                    ["Interface / Lib", "#A6A29A"],
                    ["Issue", "#991B1B"],
                  ].map(([label, color]) => (
                    <div key={label} className="flex items-center gap-1.5">
                      <span
                        className="h-2.5 w-2.5 shrink-0 rounded-full"
                        style={{ backgroundColor: color }}
                      />
                      <span className="truncate">{label}</span>
                    </div>
                  ))}
                </div>
              </div>
            </Card>
          </div>
        )}
      </div>
    </div>
  );
}
