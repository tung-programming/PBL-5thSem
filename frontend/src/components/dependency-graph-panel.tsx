"use client";

import { memo, useCallback, useEffect, useMemo, useState } from "react";
import { Background, Controls, MiniMap, ReactFlow, ReactFlowProvider, Handle, Position, useNodesState, useReactFlow, useOnViewportChange } from "@xyflow/react";
import type { Edge, Node, NodeProps } from "@xyflow/react";
import { api, Graph } from "../lib/api";
import { collapsibleDescendantIds, dependencyPathIds, descendantIds, graphLayout, nodeHeight, nodeWidth } from "./graph-layout";
import type { LayoutMode } from "./graph-layout";
import "./dependency-graph.css";

type Alert = { package_version_id: string; severity: string; status: string; vulnerability_id: string };
type SecurityState = "normal" | "vulnerable" | "high-risk" | "unknown";
type PackageData = { label: string; version: string; ecosystem: string; dependencyType: string; depth: number; security: SecurityState; alertCount: number; selected: boolean; dimmed: boolean; lowZoom: boolean; collapsedCount: number; collapsed: boolean; toggleCollapse: (id: string) => void };
type PackageNode = Node<PackageData, "package">;
type FilterMode = "all" | "direct" | "vulnerable" | "high-risk";

function PackageCard({ id, data, selected }: NodeProps<PackageNode>) {
  return <div className={`dep-node dep-${data.security} ${selected || data.selected ? "dep-selected" : ""} ${data.dimmed ? "dep-dimmed" : ""} ${data.lowZoom ? "dep-low-zoom" : ""}`} title={`${data.label} ${data.version}`}>
    <Handle type="target" position={Position.Left}/>
    <span className="dep-status-mark" aria-hidden="true">{data.security === "high-risk" ? "!" : data.security === "vulnerable" ? "●" : data.security === "unknown" ? "?" : "○"}</span>
    <span className="dep-label">{data.label}</span>
    <span className="dep-version">{data.lowZoom ? data.security === "normal" ? "Package" : data.security === "high-risk" ? "High risk" : data.security === "vulnerable" ? "Vulnerable" : "Security unknown" : `${data.version} · ${data.ecosystem}`}</span>
    {!data.lowZoom && <span className="dep-type">{data.dependencyType === "DIRECT" ? "Direct" : "Transitive"}{data.alertCount ? ` · ${data.alertCount} alert${data.alertCount === 1 ? "" : "s"}` : ""}</span>}
    {data.collapsedCount > 0 && <button className="dep-collapse" aria-label={`${data.collapsed ? "Expand" : "Collapse"} ${data.collapsedCount} downstream packages`} title={`${data.collapsed ? "Expand" : "Collapse"} ${data.collapsedCount} descendants`} onClick={(event) => { event.stopPropagation(); data.toggleCollapse(id); }}>{data.collapsed ? "+" : "−"}{data.collapsed && data.collapsedCount > 1 ? data.collapsedCount : ""}</button>}
    <Handle type="source" position={Position.Right}/>
  </div>;
}
const nodeTypes = { package: memo(PackageCard) };

function ZoomTracker({ onZoom }: { onZoom: (zoom: number) => void }) {
  const { getZoom } = useReactFlow();
  useOnViewportChange({ onChange: (viewport) => onZoom(viewport.zoom) });
  useEffect(() => onZoom(getZoom()), [getZoom, onZoom]);
  return null;
}

function DependencyGraphCanvas({ graph, token, projectId, onNavigateAlerts }: { graph: Graph | null; token: string; projectId: string; onNavigateAlerts: () => void }) {
  const [layout, setLayout] = useState<LayoutMode>("layered");
  const [filter, setFilter] = useState<FilterMode>("all");
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [maxDepth, setMaxDepth] = useState(99);
  const [collapsedIds, setCollapsedIds] = useState<Set<string>>(new Set());
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [alertsLoaded, setAlertsLoaded] = useState(false);
  const [alertsPartial, setAlertsPartial] = useState(false);
  const [alertsMessage, setAlertsMessage] = useState("");
  const [graphLayoutError, setGraphLayoutError] = useState("");
  const [isLayingOut, setIsLayingOut] = useState(true);
  const [zoom, setZoom] = useState(1);
  const [fullscreen, setFullscreen] = useState(false);
  const [baseNodes, setBaseNodes, onNodesChange] = useNodesState<PackageNode>([]);
  const { setCenter, fitView, getNode } = useReactFlow();

  useEffect(() => {
    let active = true;
    api<{ items: Alert[]; total?: number }>(`/projects/${projectId}/alerts?page_size=100`, token)
      .then((page) => { if (active) { const partial = (page.total ?? 0) > page.items.length; setAlerts(page.items); setAlertsPartial(partial); setAlertsLoaded(true); setAlertsMessage(partial ? `Showing package security state from ${page.items.length} of ${page.total} alerts` : ""); } })
      .catch(() => { if (active) { setAlerts([]); setAlertsPartial(false); setAlertsLoaded(true); setAlertsMessage("Security alerts could not be loaded; package status is unavailable."); } });
    return () => { active = false; };
  }, [projectId, token]);

  const geometryNodes = useMemo<PackageNode[]>(() => (graph?.nodes ?? []).map((node) => ({
    id: node.id, type: "package", position: { x: 0, y: 0 },
    data: { label: node.label, version: node.version, ecosystem: node.ecosystem, dependencyType: node.dependency_type, depth: node.depth, security: "normal", alertCount: 0, selected: false, dimmed: false, lowZoom: false, collapsedCount: 0, collapsed: false, toggleCollapse: () => undefined },
  })), [graph]);
  const rawNodes = useMemo<PackageNode[]>(() => {
    const alertByPackage = new Map<string, Alert[]>();
    for (const alert of alerts) alertByPackage.set(alert.package_version_id, [...(alertByPackage.get(alert.package_version_id) ?? []), alert]);
    return geometryNodes.map((node) => {
      const packageAlerts = (alertByPackage.get(node.id) ?? []).filter((alert) => !["RESOLVED", "IGNORED"].includes(alert.status));
      const highRisk = packageAlerts.some((alert) => ["HIGH", "CRITICAL"].includes(alert.severity.toUpperCase()));
      const security: SecurityState = highRisk ? "high-risk" : packageAlerts.length ? "vulnerable" : !alertsLoaded || alertsPartial ? "unknown" : "normal";
      return { ...node, data: { ...node.data, security, alertCount: packageAlerts.length } };
    });
  }, [geometryNodes, alerts, alertsLoaded, alertsPartial]);
  const allEdges = useMemo<Edge[]>(() => (graph?.edges ?? []).map((edge) => ({ id: edge.id, source: edge.source, target: edge.target, type: "smoothstep", style: { stroke: "#93aa9c", strokeWidth: 1.3 }, data: { dependencyType: edge.dependency_type } })), [graph]);
  const vulnerableIds = useMemo(() => new Set(rawNodes.filter((node) => ["vulnerable", "high-risk"].includes(node.data.security)).map((node) => node.id)), [rawNodes]);
  const highRiskIds = useMemo(() => new Set(rawNodes.filter((node) => node.data.security === "high-risk").map((node) => node.id)), [rawNodes]);
  const descendantsByNode = useMemo(() => new Map(geometryNodes.map((node) => [node.id, descendantIds(node.id, allEdges)])), [geometryNodes, allEdges]);
  const collapsibleByNode = useMemo(() => new Map(geometryNodes.map((node) => [node.id, collapsibleDescendantIds(node.id, allEdges)])), [geometryNodes, allEdges]);
  const matches = useMemo(() => {
    const term = query.trim().toLocaleLowerCase();
    if (!term) return [];
    return rawNodes.filter((node) => `${node.data.label} ${node.data.version} ${node.data.ecosystem}`.toLocaleLowerCase().includes(term)).slice(0, 12);
  }, [rawNodes, query]);

  const layoutNodes = useCallback(async (mode: LayoutMode, center: string | null, collapsed: Set<string>) => {
    const hidden = new Set<string>();
    for (const id of collapsed) for (const child of collapsibleByNode.get(id) ?? []) hidden.add(child);
    const input = geometryNodes.filter((node) => !hidden.has(node.id));
    const edges = allEdges.filter((edge) => !hidden.has(edge.source) && !hidden.has(edge.target));
    const points = await graphLayout(input, edges, mode, center);
    const positions = new Map(input.map((node, index) => [node.id, points[index]]));
    return input.map((node) => {
      const collapsedCount = collapsibleByNode.get(node.id)?.size ?? 0;
      return { ...node, position: positions.get(node.id) ?? node.position, data: { ...node.data, collapsedCount, collapsed: collapsed.has(node.id), toggleCollapse: (id: string) => setCollapsedIds((current) => { const next = new Set(current); next.has(id) ? next.delete(id) : next.add(id); return next; }) } };
    });
  }, [geometryNodes, allEdges, descendantsByNode, collapsibleByNode]);

  const layoutCenter = layout === "radial" ? selectedId : null;
  useEffect(() => {
    let active = true;
    setIsLayingOut(true);
    setGraphLayoutError("");
    void layoutNodes(layout, layoutCenter, collapsedIds).then((laidOut) => {
      if (active) {
        setBaseNodes(laidOut);
        setIsLayingOut(false);
        requestAnimationFrame(() => {
          if (layout === "radial" && layoutCenter) {
            const node = getNode(layoutCenter);
            if (node) setCenter(node.position.x + nodeWidth / 2, node.position.y + nodeHeight / 2, { zoom: 0.9, duration: 450 });
          } else void fitView({ padding: 0.16, minZoom: 0.28, maxZoom: 1.05, duration: 450 });
        });
      }
    }).catch((cause: unknown) => {
      if (active) { setGraphLayoutError(cause instanceof Error ? cause.message : "Could not calculate graph layout"); setIsLayingOut(false); }
    });
    return () => { active = false; };
  // Layout intentionally reruns only for explicit graph visualization changes, not drag events.
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layout, geometryNodes, collapsedIds, layoutCenter, layoutNodes, setBaseNodes, getNode, setCenter, fitView]);

  const visibleNodeIds = useMemo(() => {
    const ids = new Set(baseNodes.map((node) => node.id));
    let selectedSet = new Set(ids);
    if (filter === "direct") selectedSet = new Set(baseNodes.filter((node) => node.data.dependencyType === "DIRECT").map((node) => node.id));
    if (filter === "vulnerable") {
      selectedSet = new Set(vulnerableIds);
      for (const id of vulnerableIds) for (const ancestor of rawNodes.map((node) => node.id)) {
        if (descendantsByNode.get(ancestor)?.has(id)) selectedSet.add(ancestor);
      }
    }
    if (filter === "high-risk") {
      selectedSet = new Set(highRiskIds);
      for (const id of highRiskIds) for (const ancestor of rawNodes.map((node) => node.id)) {
        if (descendantsByNode.get(ancestor)?.has(id)) selectedSet.add(ancestor);
      }
    }
    if (selectedId) selectedSet.add(selectedId);
    return new Set([...selectedSet].filter((id) => ids.has(id) && (rawNodes.find((node) => node.id === id)?.data.depth ?? 0) <= maxDepth));
  }, [baseNodes, filter, vulnerableIds, highRiskIds, selectedId, rawNodes, descendantsByNode, maxDepth]);
  const highlightedIds = useMemo(() => selectedId ? dependencyPathIds(selectedId, allEdges, [...visibleNodeIds]) : null, [selectedId, allEdges, visibleNodeIds]);
  const rawNodeById = useMemo(() => new Map(rawNodes.map((node) => [node.id, node])), [rawNodes]);
  const nodes = useMemo(() => baseNodes.filter((node) => visibleNodeIds.has(node.id)).map((node) => {
    const latest = rawNodeById.get(node.id);
    return { ...node, selected: node.id === selectedId, data: { ...node.data, ...(latest?.data ?? {}), selected: node.id === selectedId, dimmed: !!highlightedIds && !highlightedIds.has(node.id), lowZoom: zoom < 0.62 && node.id !== selectedId } };
  }), [baseNodes, visibleNodeIds, selectedId, highlightedIds, zoom, rawNodeById]);
  const visibleEdges = useMemo<Edge[]>(() => {
    return allEdges.filter((edge) => visibleNodeIds.has(edge.source) && visibleNodeIds.has(edge.target)).map((edge) => {
      const highlighted = !highlightedIds || (highlightedIds.has(edge.source) && highlightedIds.has(edge.target));
      return { ...edge, style: { stroke: highlighted ? "#668b75" : "#bdc9c1", strokeWidth: highlighted && highlightedIds ? 2.4 : 1.25, opacity: highlighted ? 0.82 : 0.18 }, animated: false };
    });
  }, [allEdges, visibleNodeIds, highlightedIds]);
  const selected = rawNodes.find((node) => node.id === selectedId) ?? null;
  const directDependencies = selected ? allEdges.filter((edge) => edge.source === selected.id).map((edge) => rawNodes.find((node) => node.id === edge.target)).filter(Boolean) : [];
  const dependents = selected ? allEdges.filter((edge) => edge.target === selected.id).map((edge) => rawNodes.find((node) => node.id === edge.source)).filter(Boolean) : [];

  const focusNode = useCallback((id: string) => {
    setSelectedId(id);
    setFilter("all");
    setMaxDepth(99);
    setQuery("");
    setCollapsedIds((current) => new Set([...current].filter((collapsedId) => !descendantsByNode.get(collapsedId)?.has(id))));
    requestAnimationFrame(() => {
      const node = getNode(id);
      if (node) setCenter(node.position.x + nodeWidth / 2, node.position.y + nodeHeight / 2, { zoom: 1.1, duration: 550 });
    });
  }, [getNode, setCenter, descendantsByNode]);
  const resetLayout = useCallback(() => {
    setIsLayingOut(true);
    setGraphLayoutError("");
    void layoutNodes(layout, layout === "radial" ? selectedId : null, collapsedIds).then((next) => {
      setBaseNodes(next);
      setIsLayingOut(false);
      requestAnimationFrame(() => void fitView({ padding: 0.16, minZoom: 0.28, maxZoom: 1.05, duration: 450 }));
    }).catch((cause: unknown) => { setIsLayingOut(false); setGraphLayoutError(cause instanceof Error ? cause.message : "Could not calculate graph layout"); });
  }, [layout, selectedId, collapsedIds, layoutNodes, setBaseNodes, fitView]);
  const focusSelected = useCallback(() => {
    if (!selectedId) { void fitView({ padding: 0.16, minZoom: 0.28, maxZoom: 1.05, duration: 450 }); return; }
    const node = getNode(selectedId);
    if (node) setCenter(node.position.x + nodeWidth / 2, node.position.y + nodeHeight / 2, { zoom: 1.1, duration: 500 });
  }, [selectedId, fitView, getNode, setCenter]);

  if (!graph?.nodes?.length) return <div className="panel empty">No dependencies found for this project. Import a repository or ingest a manifest to build its dependency graph.</div>;

  return <div className={`panel dependency-panel ${fullscreen ? "dependency-fullscreen" : ""}`}>
    <div className="dependency-heading"><div><h2 className="panel-title">Dependency graph</h2><div className="subtle">{rawNodes.length} packages · {allEdges.length} relationships{!alertsLoaded && " · loading security status"}{alertsMessage ? ` · ${alertsMessage}` : ""}</div></div><span className="badge">{selectedId ? "Investigation mode" : "Overview"}</span></div>
    <div className="graph-toolbar">
      <div className="graph-search"><label htmlFor="dep-search">Search dependencies</label><input id="dep-search" type="search" placeholder="Search name, version, or ecosystem…" value={query} onChange={(event) => setQuery(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter" && matches[0]) focusNode(matches[0].id); }}/>{matches.length > 0 && <div className="graph-search-results">{matches.map((node) => <button key={node.id} onClick={() => focusNode(node.id)}><strong>{node.data.label}</strong><span>{node.data.version} · {node.data.ecosystem}</span></button>)}</div>}</div>
      <label className="graph-select">Layout<select value={layout} onChange={(event) => setLayout(event.target.value as LayoutMode)}><option value="layered">Layered</option><option value="force">Force-directed</option><option value="radial">Radial</option></select></label>
      <div className="graph-filters" role="group" aria-label="Dependency filters">{([["all", "All"], ["direct", "Direct"], ["vulnerable", "Vulnerable"], ["high-risk", "High risk"]] as const).map(([key, label]) => <button key={key} className={filter === key ? "active" : ""} onClick={() => setFilter(key)}>{label}{key === "vulnerable" ? ` ${vulnerableIds.size}` : key === "high-risk" ? ` ${highRiskIds.size}` : ""}</button>)}</div>
      <label className="graph-depth">Depth ≤ {maxDepth === 99 ? "All" : maxDepth}<input type="range" min="0" max={Math.max(1, ...rawNodes.map((node) => node.data.depth))} value={Math.min(maxDepth, Math.max(1, ...rawNodes.map((node) => node.data.depth)))} onChange={(event) => setMaxDepth(Number(event.target.value))}/></label>
      <div className="graph-actions"><button className="btn" onClick={() => void fitView({ padding: 0.16, minZoom: 0.28, maxZoom: 1.05, duration: 450 })}>Fit</button><button className="btn" onClick={focusSelected}>Focus</button><button className="btn" onClick={resetLayout}>Reset layout</button><button className="btn graph-fullscreen-button" onClick={() => setFullscreen((value) => !value)}>{fullscreen ? "Exit full screen" : "Full screen"}</button></div>
    </div>
    {alertsMessage && <div className="graph-alert-note" role="status">{alertsMessage}</div>}
    {graphLayoutError && <div className="error" role="alert">Graph layout failed: {graphLayoutError}</div>}
    <div className={`graph-workspace ${selected ? "has-details" : ""}`}>
      <div className="graphbox dependency-canvas" role="region" aria-label="Interactive dependency graph">
        {isLayingOut && baseNodes.length === 0 ? <div className="empty graph-filter-empty">Arranging dependency graph…</div> : nodes.length === 0 ? <div className="empty graph-filter-empty">No packages match these filters. Choose All or increase the depth limit.</div> : <ReactFlow nodes={nodes} edges={visibleEdges} nodeTypes={nodeTypes} onNodesChange={onNodesChange} onNodeClick={(_, node) => focusNode(node.id)} onPaneClick={() => setSelectedId(null)} nodesDraggable fitView fitViewOptions={{ padding: 0.16, minZoom: 0.28, maxZoom: 1.05 }} minZoom={0.12} maxZoom={1.8} proOptions={{ hideAttribution: false }}>
          <ZoomTracker onZoom={setZoom}/><Background color="#e3ebe5" gap={22}/><Controls position="bottom-left" showInteractive={false}/><MiniMap position="bottom-right" pannable zoomable nodeColor={(node) => { const item = node.data as PackageData; return node.selected ? "#245c45" : item.security === "high-risk" ? "#c65d52" : item.security === "vulnerable" ? "#e4a45c" : item.security === "unknown" ? "#c5cec8" : item.dependencyType === "DIRECT" ? "#5a9271" : "#a9bab0"; }} maskColor="rgba(239,245,240,0.72)"/>
        </ReactFlow>}
      </div>
      {selected && <aside className="dep-details" aria-label="Selected package details"><div className="dep-details-top"><div><span className={`dep-security-tag ${selected.data.security}`}>{selected.data.security === "high-risk" ? "High risk" : selected.data.security === "vulnerable" ? "Vulnerable" : selected.data.security === "unknown" ? "Security unknown" : "No active alert"}</span><h3 title={selected.data.label}>{selected.data.label}</h3><p>{selected.data.version} · {selected.data.ecosystem}</p></div><button className="btn" aria-label="Close package details" onClick={() => setSelectedId(null)}>×</button></div>
        <dl className="dep-facts"><div><dt>Dependency type</dt><dd>{selected.data.dependencyType === "DIRECT" ? "Direct" : "Transitive"}</dd></div><div><dt>Dependency depth</dt><dd>{selected.data.depth}</dd></div><div><dt>Active alerts loaded</dt><dd>{selected.data.security === "unknown" ? "Not available" : `${selected.data.alertCount}${alertsPartial ? " · partial" : ""}`}</dd></div><div><dt>Latest version</dt><dd>Not available</dd></div></dl>
        <div className="dep-neighbors"><h4>Depends on <span>{directDependencies.length}</span></h4>{directDependencies.length ? directDependencies.map((item) => item && <button key={item.id} onClick={() => focusNode(item.id)}>{item.data.label}<small>{item.data.version}</small></button>) : <p>Not available</p>}</div>
        <div className="dep-neighbors"><h4>Used by <span>{dependents.length}</span></h4>{dependents.length ? dependents.map((item) => item && <button key={item.id} onClick={() => focusNode(item.id)}>{item.data.label}<small>{item.data.version}</small></button>) : <p>Not available</p>}</div>
        {(collapsibleByNode.get(selected.id)?.size ?? 0) > 0 && (
          <button className="btn dep-collapse-action" onClick={() => setCollapsedIds((current) => {
            const next = new Set(current);
            if (next.has(selected.id)) next.delete(selected.id); else next.add(selected.id);
            return next;
          })}>{collapsedIds.has(selected.id) ? "Expand" : "Collapse"} downstream packages ({collapsibleByNode.get(selected.id)?.size})</button>
        )}
        <button className="btn" onClick={focusSelected}>Center package</button>
        {selected.data.alertCount > 0 && <button className="btn" onClick={onNavigateAlerts}>View project alerts</button>}
      </aside>}
    </div>
    <div className="graph-legend"><span><i className="legend-direct"/>Direct dependency</span><span><i className="legend-transitive"/>Transitive dependency</span><span><i className="legend-vulnerable"/>Vulnerable</span><span><i className="legend-high"/>High/Critical alert</span><span><i className="legend-unknown"/>Security unavailable</span></div>
  </div>;
}

export default function DependencyGraphPanel({ graph, token, projectId, onNavigateAlerts }: { graph: Graph | null; token: string; projectId: string; onNavigateAlerts: () => void }) {
  return <ReactFlowProvider><DependencyGraphCanvas graph={graph} token={token} projectId={projectId} onNavigateAlerts={onNavigateAlerts}/></ReactFlowProvider>;
}
