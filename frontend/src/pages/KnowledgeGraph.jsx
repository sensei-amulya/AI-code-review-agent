import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import ForceGraph2D from "react-force-graph-2d";
import { useLocation, useNavigate } from "react-router-dom";
import { API_URL } from "../api/report";

const NODE_COLORS = {
  Repository: "#0f172a",
  Project: "#1e293b",
  File: "#475569",
  Class: "#334155",
  Function: "#64748b",
  Method: "#64748b",
  Interface: "#94a3b8",
  Module: "#94a3b8",
  Library: "#cbd5e1",
  Issue: "#1e293b",
};

const FILTER_TYPES = [
  { id: "ALL", label: "All" },
  { id: "File", label: "Files" },
  { id: "Class", label: "Classes" },
  { id: "Function", label: "Functions" },
  { id: "Library", label: "Libraries" },
  { id: "Issue", label: "Issues" },
];

const LEGEND_ITEMS = [
  { label: "Repository", fill: "#0f172a", border: "#0f172a" },
  { label: "Class", fill: "#334155", border: "#334155" },
  { label: "File", fill: "#475569", border: "#475569" },
  { label: "Function / Method", fill: "#64748b", border: "#64748b" },
  { label: "Interface / Module", fill: "#94a3b8", border: "#64748b" },
  { label: "Library", fill: "#cbd5e1", border: "#94a3b8" },
  { label: "Issue", fill: "#1e293b", border: "#0f172a", ringed: true },
];

export default function KnowledgeGraph() {
  const navigate = useNavigate();
  const location = useLocation();
  const containerRef = useRef(null);

  const repoId = location.state?.repoId || localStorage.getItem("repo_id");

  const [graph, setGraph] = useState({ nodes: [], links: [] });
  const [loading, setLoading] = useState(() => Boolean(repoId));
  const [error, setError] = useState(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [selectedNodeId, setSelectedNodeId] = useState(null);
  const [nodeLoading, setNodeLoading] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [typeFilter, setTypeFilter] = useState("ALL");
  const [dimensions, setDimensions] = useState({ width: 0, height: 0 });

  const fetchGraph = useCallback(async (activeRepoId, signal) => {
    if (!activeRepoId) {
      setGraph({ nodes: [], links: [] });
      setError(null);
      setLoading(false);
      return;
    }

    setLoading(true);
    setError(null);

    try {
      const response = await fetch(`${API_URL}/repository/${activeRepoId}/graph`, {
        signal,
      });
      let data = null;
      try {
        data = await response.json();
      } catch {
        data = null;
      }

      if (!response.ok || !data?.success || !data?.graph) {
        const message =
          data?.message ||
          data?.error ||
          `Failed to load knowledge graph (HTTP ${response.status}).`;
        throw new Error(message);
      }

      setGraph({
        nodes: Array.isArray(data.graph.nodes) ? data.graph.nodes : [],
        links: Array.isArray(data.graph.links) ? data.graph.links : [],
      });
    } catch (err) {
      if (err.name === "AbortError") return;
      setGraph({ nodes: [], links: [] });
      setError(err.message || "Unable to reach the knowledge graph service.");
    } finally {
      if (!signal?.aborted) {
        setLoading(false);
      }
    }
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    Promise.resolve().then(() => {
      if (!controller.signal.aborted) {
        fetchGraph(repoId, controller.signal);
      }
    });
    return () => controller.abort();
  }, [repoId, fetchGraph]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;

    const applySize = (rawWidth, rawHeight) => {
      const nextWidth = Math.floor(rawWidth);
      const nextHeight = Math.floor(rawHeight);
      if (nextWidth <= 0 || nextHeight <= 0) return;

      setDimensions((prev) =>
        prev.width === nextWidth && prev.height === nextHeight
          ? prev
          : { width: nextWidth, height: nextHeight }
      );
    };

    const measureFromRect = () => {
      const rect = el.getBoundingClientRect();
      applySize(rect.width, rect.height);
    };

    const rafId = window.requestAnimationFrame(measureFromRect);

    let observer = null;
    if (typeof ResizeObserver !== "undefined") {
      observer = new ResizeObserver((entries) => {
        for (const entry of entries) {
          const { width, height } = entry.contentRect;
          if (width > 0 && height > 0) {
            applySize(width, height);
          } else {
            measureFromRect();
          }
        }
      });
      observer.observe(el);
    }

    window.addEventListener("resize", measureFromRect);

    return () => {
      window.cancelAnimationFrame(rafId);
      if (observer) observer.disconnect();
      window.removeEventListener("resize", measureFromRect);
    };
  }, [loading, error, graph.nodes.length]);

  const filteredGraph = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q && typeFilter === "ALL") {
      return graph;
    }

    const visibleNodes = graph.nodes.filter((n) => {
      const matchesType =
        typeFilter === "ALL" ||
        n.type === typeFilter ||
        (typeFilter === "Function" && n.type === "Method") ||
        n.type === "Repository";
      const matchesQuery =
        !q ||
        (n.label || "").toLowerCase().includes(q) ||
        (n.properties?.path || "").toLowerCase().includes(q) ||
        (n.properties?.name || "").toLowerCase().includes(q);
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

  const nodeColor = useCallback((node) => {
    return NODE_COLORS[node.type] || "#64748b";
  }, []);

  const inspectNode = useCallback(async (node) => {
    if (!node) return;
    setSelectedNodeId(node.id);
    setNodeLoading(true);

    try {
      const response = await fetch(`${API_URL}/node/${encodeURIComponent(node.id)}`);
      if (response.ok) {
        const data = await response.json();
        if (data?.success && data?.details) {
          setSelectedNode(data.details);
          setNodeLoading(false);
          return;
        }
      }
    } catch {
      // Fallback to inline node properties
    }

    setSelectedNode({
      type: node.type,
      properties: node.properties || { label: node.label },
      children: [],
    });
    setNodeLoading(false);
  }, []);

  if (loading) {
    return (
      <div className="min-h-[calc(100vh-49px)] bg-slate-50 px-4 py-4 sm:px-6 flex items-center justify-center">
        <div className="bg-white border border-slate-200 rounded-lg px-5 py-3 text-xs text-slate-500 shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
          Loading knowledge graph...
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-[calc(100vh-49px)] bg-slate-50 py-4 px-4 sm:px-6">
      <div className="max-w-7xl mx-auto space-y-3">
        {/* Compact Header & Controls */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-base font-semibold tracking-tight text-slate-900">
              Knowledge Graph
            </h1>
            <p className="text-xs text-slate-500 tabular-nums">
              {repoId
                ? `${filteredGraph.nodes.length} nodes · ${filteredGraph.links.length} relationships`
                : "No repository selected"}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {repoId && graph.nodes.length > 0 && (
              <div className="relative">
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Filter nodes..."
                  aria-label="Filter graph nodes"
                  className="w-48 rounded-md border border-slate-300 bg-white px-2.5 py-1.5 pr-7 text-xs text-slate-900 placeholder:text-slate-400 transition-colors duration-150 focus:border-slate-400 focus:outline-none"
                />
                {searchQuery && (
                  <button
                    type="button"
                    onClick={() => setSearchQuery("")}
                    aria-label="Clear node filter"
                    className="absolute right-2 top-1/2 -translate-y-1/2 text-xs text-slate-400 hover:text-slate-700 cursor-pointer"
                  >
                    ×
                  </button>
                )}
              </div>
            )}

            <button
              type="button"
              onClick={() =>
                navigate("/report", repoId ? { state: { repoId } } : undefined)
              }
              className="rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900 cursor-pointer"
            >
              View Report
            </button>
          </div>
        </div>

        {/* Type Filter Strip */}
        {repoId && !error && graph.nodes.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5">
            {FILTER_TYPES.map((ft) => {
              const active = typeFilter === ft.id;
              return (
                <button
                  key={ft.id}
                  type="button"
                  onClick={() => setTypeFilter(ft.id)}
                  aria-pressed={active}
                  className={`rounded-md px-2.5 py-1 text-xs font-medium transition-colors duration-150 cursor-pointer ${
                    active
                      ? "bg-slate-900 text-white"
                      : "border border-slate-200 bg-white text-slate-600 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
                  }`}
                >
                  {ft.label}
                </button>
              );
            })}
          </div>
        )}

        {/* Missing Repo Empty State */}
        {!repoId ? (
          <div className="rounded-lg border border-slate-200 bg-white p-8 text-center shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
            <p className="text-sm font-medium text-slate-900">
              No repository selected
            </p>
            <p className="mt-1 text-xs text-slate-500">
              Upload a ZIP archive or clone a GitHub repository to explore its code structure graph.
            </p>
            <button
              type="button"
              onClick={() => navigate("/upload")}
              className="mt-4 rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800 cursor-pointer"
            >
              Upload Repository
            </button>
          </div>
        ) : error ? (
          /* Neutral Inline Error & Retry Banner */
          <div
            role="alert"
            className="rounded-lg border border-slate-200 bg-white p-5 shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
          >
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-sm font-medium text-slate-900">
                  Unable to load knowledge graph
                </p>
                <p className="mt-0.5 text-xs text-slate-500">{error}</p>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => fetchGraph(repoId)}
                  className="rounded-md bg-slate-900 px-3 py-1.5 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800 cursor-pointer"
                >
                  Retry
                </button>
                <button
                  type="button"
                  onClick={() => navigate("/upload")}
                  className="rounded-md border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 transition-colors duration-150 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900 cursor-pointer"
                >
                  Upload Repository
                </button>
              </div>
            </div>
          </div>
        ) : graph.nodes.length === 0 ? (
          /* Empty Graph State */
          <div className="rounded-lg border border-slate-200 bg-white p-8 text-center shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
            <p className="text-sm font-medium text-slate-900">
              No graph data available
            </p>
            <p className="mt-1 text-xs text-slate-500">
              This repository does not have any indexed nodes yet. Upload or clone a repository to generate its code graph.
            </p>
            <button
              type="button"
              onClick={() => navigate("/upload")}
              className="mt-4 rounded-md bg-slate-900 px-4 py-2 text-xs font-medium text-white transition-colors duration-150 hover:bg-slate-800 cursor-pointer"
            >
              Upload Repository
            </button>
          </div>
        ) : (
          /* Main Graph Workspace + Sidebar */
          <div className="flex flex-col lg:flex-row gap-3 lg:h-[calc(100vh-156px)] min-h-[460px]">
            <div
              ref={containerRef}
              className="relative flex-1 min-w-0 bg-white border border-slate-200 rounded-lg overflow-hidden min-h-[420px] shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
            >
              {dimensions.width > 0 && dimensions.height > 0 && (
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
                  linkColor={() => "#e2e8f0"}
                  linkWidth={0.9}
                  onNodeClick={inspectNode}
                  nodeCanvasObject={(node, ctx, globalScale) => {
                    let radius = 4;
                    if (node.type === "Repository") radius = 9.5;
                    else if (node.type === "File") radius = 6.5;
                    else if (node.type === "Class" || node.type === "Interface") {
                      radius = 5.5;
                    }

                    const isSelected = selectedNodeId === node.id;

                    if (isSelected || node.type === "Issue") {
                      ctx.beginPath();
                      ctx.arc(node.x, node.y, radius + 2.2, 0, 2 * Math.PI);
                      ctx.strokeStyle = isSelected ? "#0f172a" : "#94a3b8";
                      ctx.lineWidth = (isSelected ? 1.5 : 1) / globalScale;
                      ctx.stroke();
                    }

                    ctx.beginPath();
                    ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI);
                    ctx.fillStyle = nodeColor(node);
                    ctx.fill();
                    ctx.strokeStyle =
                      node.type === "Library" ? "#94a3b8" : "#ffffff";
                    ctx.lineWidth = 1 / globalScale;
                    ctx.stroke();

                    if (globalScale > 1.55) {
                      const fontSize = 11 / globalScale;
                      ctx.font = `500 ${fontSize}px -apple-system, BlinkMacSystemFont, "Inter", sans-serif`;
                      ctx.fillStyle = "#1e293b";
                      ctx.fillText(node.label || "", node.x + radius + 3, node.y + 3);
                    }
                  }}
                />
              )}

              {filteredGraph.nodes.length === 0 && (
                <div className="pointer-events-none absolute inset-0 flex items-center justify-center bg-white/80 p-4">
                  <div className="pointer-events-auto rounded-lg border border-slate-200 bg-white px-4 py-3 text-center shadow-[0_1px_2px_rgba(15,23,42,0.03)]">
                    <p className="text-xs font-medium text-slate-700">
                      No matching nodes
                    </p>
                    <button
                      type="button"
                      onClick={() => {
                        setSearchQuery("");
                        setTypeFilter("ALL");
                      }}
                      className="mt-2 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-medium text-slate-700 hover:border-slate-300 hover:bg-slate-50 cursor-pointer"
                    >
                      Reset Filters
                    </button>
                  </div>
                </div>
              )}
            </div>

            {/* Sidebar: Node Details & Legend */}
            <aside className="w-full lg:w-80 bg-white border border-slate-200 rounded-lg p-4 overflow-y-auto shrink-0 shadow-[0_1px_2px_rgba(15,23,42,0.03)] flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-center justify-between gap-2 mb-3">
                  <h2 className="text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                    Node Details
                  </h2>
                  {selectedNode && (
                    <button
                      type="button"
                      onClick={() => {
                        setSelectedNode(null);
                        setSelectedNodeId(null);
                      }}
                      className="text-[11px] text-slate-400 hover:text-slate-700 transition-colors cursor-pointer"
                    >
                      Clear
                    </button>
                  )}
                </div>

                {nodeLoading ? (
                  <p className="text-xs text-slate-500">Loading node details...</p>
                ) : selectedNode ? (
                  <div className="text-xs space-y-3">
                    <div>
                      <div className="font-medium text-slate-900 text-sm break-all">
                        {selectedNode.properties?.name ||
                          selectedNode.properties?.path ||
                          selectedNode.properties?.label ||
                          selectedNode.properties?.id ||
                          "Node"}
                      </div>
                      <span className="inline-block mt-1.5 rounded border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                        {selectedNode.type || "Node"}
                      </span>
                    </div>

                    <div className="border-t border-slate-200 pt-2.5 space-y-1.5">
                      <div className="text-[11px] font-medium text-slate-700">
                        Properties
                      </div>
                      {Object.keys(selectedNode.properties || {}).length > 0 ? (
                        Object.entries(selectedNode.properties).map(([key, value]) => (
                          <div
                            key={key}
                            className="text-slate-600 break-all leading-relaxed"
                          >
                            <span className="font-medium text-slate-800">{key}:</span>{" "}
                            <span className="font-mono text-[11px]">
                              {typeof value === "object"
                                ? JSON.stringify(value)
                                : String(value)}
                            </span>
                          </div>
                        ))
                      ) : (
                        <p className="text-slate-400">No properties available.</p>
                      )}
                    </div>

                    {selectedNode.children && selectedNode.children.length > 0 && (
                      <div className="border-t border-slate-200 pt-2.5 space-y-1.5">
                        <div className="text-[11px] font-medium text-slate-700 tabular-nums">
                          Connected ({selectedNode.children.length})
                        </div>
                        <div className="space-y-1.5">
                          {selectedNode.children.slice(0, 20).map((child, index) => (
                            <div
                              key={index}
                              className="rounded-md border border-slate-100 bg-slate-50 px-2.5 py-2"
                            >
                              <div className="text-[11px] text-slate-500">
                                {child.relationship}
                                {child.target?.length
                                  ? ` · ${child.target.join(", ")}`
                                  : ""}
                              </div>
                              <div className="truncate font-medium text-slate-900">
                                {child.properties?.name ||
                                  child.properties?.path ||
                                  child.properties?.rule ||
                                  "Node"}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                ) : (
                  <p className="text-xs leading-relaxed text-slate-500">
                    Click any node in the graph to inspect its properties and cross-file connections.
                  </p>
                )}
              </div>

              <div className="border-t border-slate-200 pt-3">
                <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-500 mb-2">
                  Legend
                </div>
                <div className="grid grid-cols-2 gap-1.5 text-xs text-slate-600">
                  {LEGEND_ITEMS.map((item) => (
                    <div key={item.label} className="flex items-center gap-1.5">
                      <span
                        className={`h-2.5 w-2.5 rounded-full shrink-0 border ${
                          item.ringed ? "ring-1 ring-slate-400 ring-offset-1" : ""
                        }`}
                        style={{
                          backgroundColor: item.fill,
                          borderColor: item.border,
                        }}
                      />
                      <span className="truncate">{item.label}</span>
                    </div>
                  ))}
                </div>
              </div>
            </aside>
          </div>
        )}
      </div>
    </div>
  );
}
