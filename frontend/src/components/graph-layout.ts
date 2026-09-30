import type { Edge, Node } from "@xyflow/react";

export type LayoutMode = "layered" | "force" | "radial";
export type GraphPoint = { x: number; y: number };

const nodeWidth = 200;
const nodeHeight = 66;

function adjacency(nodes: Node[], edges: Edge[]) {
  const ids = new Set(nodes.map((node) => node.id));
  const outgoing = new Map<string, string[]>();
  const incoming = new Map<string, string[]>();
  for (const id of ids) { outgoing.set(id, []); incoming.set(id, []); }
  for (const edge of edges) {
    if (!ids.has(edge.source) || !ids.has(edge.target)) continue;
    outgoing.get(edge.source)!.push(edge.target);
    incoming.get(edge.target)!.push(edge.source);
  }
  return { outgoing, incoming };
}

function stableSort(nodes: Node[]) {
  return [...nodes].sort((a, b) => String(a.data.label).localeCompare(String(b.data.label)) || a.id.localeCompare(b.id));
}

export async function graphLayout(nodes: Node[], edges: Edge[], direction: LayoutMode, centerId?: string | null): Promise<GraphPoint[]> {
  if (!nodes.length) return [];
  const { outgoing, incoming } = adjacency(nodes, edges);
  const byId = new Map(nodes.map((node) => [node.id, node]));
  if (direction === "layered") {
    // ELK's Sugiyama layered algorithm handles branching, merges and cycles
    // better than a manually assigned grid. Load only when the graph is opened.
    const { default: ELK } = await import("elkjs/lib/elk.bundled.js");
    const elk = new ELK();
    const rootId = "__project_anchor__";
    const graph = await elk.layout({
      id: "dependency-layout",
      layoutOptions: {
        "elk.algorithm": "layered",
        "elk.direction": "RIGHT",
        "elk.edgeRouting": "ORTHOGONAL",
        "elk.spacing.nodeNode": "34",
        "elk.layered.spacing.nodeNodeBetweenLayers": "96",
        "elk.layered.crossingMinimization.strategy": "LAYER_SWEEP",
        "elk.layered.nodePlacement.strategy": "NETWORK_SIMPLEX",
        "elk.layered.considerModelOrder.strategy": "NODES_AND_EDGES",
      },
      children: [
        { id: rootId, width: 1, height: 1, layoutOptions: { "elk.invisible": "true" } },
        ...nodes.map((node) => ({ id: node.id, width: nodeWidth, height: nodeHeight })),
      ],
      edges: [
        ...edges.filter((edge) => byId.has(edge.source) && byId.has(edge.target)).map((edge) => ({ id: edge.id, sources: [edge.source], targets: [edge.target] })),
        ...nodes.filter((node) => node.data.dependencyType === "DIRECT").map((node) => ({ id: `${rootId}->${node.id}`, sources: [rootId], targets: [node.id] })),
      ],
    });
    const positions = new Map((graph.children ?? []).filter((child) => child.id !== rootId).map((child) => [child.id, { x: child.x ?? 0, y: child.y ?? 0 }]));
    return nodes.map((node) => positions.get(node.id) ?? { x: 0, y: 0 });
  }

  if (direction === "radial") {
    const center = centerId && byId.has(centerId) ? centerId : stableSort(nodes).find((node) => Number(node.data.depth) === 1)?.id ?? nodes[0].id;
    const distance = new Map<string, number>([[center, 0]]);
    const queue = [center];
    while (queue.length) {
      const id = queue.shift()!;
      for (const neighbor of [...(outgoing.get(id) ?? []), ...(incoming.get(id) ?? [])]) {
        if (!distance.has(neighbor)) { distance.set(neighbor, distance.get(id)! + 1); queue.push(neighbor); }
      }
    }
    const rings = new Map<number, Node[]>();
    for (const node of stableSort(nodes)) {
      const ring = distance.get(node.id) ?? Math.max(1, Number(node.data.depth) || 1);
      rings.set(ring, [...(rings.get(ring) ?? []), node]);
    }
    return nodes.map((node) => {
      const ring = distance.get(node.id) ?? Math.max(1, Number(node.data.depth) || 1);
      if (ring === 0) return { x: 0, y: 0 };
      const members = rings.get(ring)!;
      const index = members.findIndex((item) => item.id === node.id);
      const angle = (index / members.length) * Math.PI * 2 - Math.PI / 2;
      const radius = Math.max(230, ring * 210);
      return { x: Math.cos(angle) * radius, y: Math.sin(angle) * radius };
    });
  }

  // Bounded deterministic force relaxation: starts from API depth and stops after
  // a fixed number of iterations, so it never runs an animation loop.
  const seed = new Map<string, GraphPoint>();
  const layerCounts = new Map<number, number>();
  for (const node of stableSort(nodes)) {
    const depth = Math.max(0, Number(node.data.depth) || 0);
    const slot = layerCounts.get(depth) ?? 0;
    layerCounts.set(depth, slot + 1);
    seed.set(node.id, { x: 180 + depth * 235, y: 100 + slot * 100 });
  }
  const positions = new Map([...seed].map(([id, point]) => [id, { ...point }]));
  const ordered = stableSort(nodes);
  for (let iteration = 0; iteration < 70; iteration += 1) {
    const cooling = 1 - iteration / 70;
    const next = new Map<string, GraphPoint>();
    for (const node of ordered) {
      const point = positions.get(node.id)!;
      let fx = (seed.get(node.id)!.x - point.x) * 0.018;
      let fy = (seed.get(node.id)!.y - point.y) * 0.018;
      for (const other of ordered) {
        if (other.id === node.id) continue;
        const otherPoint = positions.get(other.id)!;
        let dx = point.x - otherPoint.x;
        let dy = point.y - otherPoint.y;
        const distanceSquared = dx * dx + dy * dy + 0.1;
        const distance = Math.sqrt(distanceSquared);
        const push = Math.min(8500 / distanceSquared, 6);
        fx += (dx / distance) * push;
        fy += (dy / distance) * push;
      }
      for (const target of outgoing.get(node.id) ?? []) {
        const other = positions.get(target)!;
        fx += (other.x - point.x - 245) * 0.008;
        fy += (other.y - point.y) * 0.008;
      }
      for (const source of incoming.get(node.id) ?? []) {
        const other = positions.get(source)!;
        fx += (other.x - point.x + 245) * 0.008;
        fy += (other.y - point.y) * 0.008;
      }
      next.set(node.id, { x: point.x + Math.max(-18, Math.min(18, fx * cooling)), y: point.y + Math.max(-18, Math.min(18, fy * cooling)) });
    }
    for (const [id, point] of next) positions.set(id, point);
  }
  return nodes.map((node) => positions.get(node.id)!);
}

export function relatedNodeIds(centerId: string, edges: Edge[], nodeIds: string[]) {
  const visible = new Set(nodeIds);
  const adjacent = new Map<string, Set<string>>();
  for (const id of visible) adjacent.set(id, new Set());
  for (const edge of edges) {
    if (visible.has(edge.source) && visible.has(edge.target)) {
      adjacent.get(edge.source)!.add(edge.target);
      adjacent.get(edge.target)!.add(edge.source);
    }
  }
  const result = new Set([centerId]);
  const queue = [centerId];
  while (queue.length) {
    const current = queue.shift()!;
    for (const next of adjacent.get(current) ?? []) if (!result.has(next)) { result.add(next); queue.push(next); }
  }
  return result;
}

export function dependencyPathIds(centerId: string, edges: Edge[], nodeIds: string[]) {
  const visible = new Set(nodeIds);
  const parents = new Map<string, string[]>();
  const children = new Map<string, string[]>();
  for (const id of visible) { parents.set(id, []); children.set(id, []); }
  for (const edge of edges) {
    if (!visible.has(edge.source) || !visible.has(edge.target)) continue;
    children.get(edge.source)!.push(edge.target);
    parents.get(edge.target)!.push(edge.source);
  }
  const trace = (links: Map<string, string[]>) => {
    const found = new Set([centerId]);
    const queue = [centerId];
    while (queue.length) for (const next of links.get(queue.shift()!) ?? []) {
      if (!found.has(next)) { found.add(next); queue.push(next); }
    }
    return found;
  };
  return new Set([...trace(parents), ...trace(children)]);
}

export function descendantIds(startId: string, edges: Edge[]) {
  const children = new Map<string, string[]>();
  for (const edge of edges) children.set(edge.source, [...(children.get(edge.source) ?? []), edge.target]);
  const found = new Set<string>();
  const queue = [...(children.get(startId) ?? [])];
  while (queue.length) {
    const id = queue.shift()!;
    if (found.has(id) || id === startId) continue;
    found.add(id);
    queue.push(...(children.get(id) ?? []));
  }
  return found;
}

export function collapsibleDescendantIds(startId: string, edges: Edge[]) {
  const candidates = descendantIds(startId, edges);
  const children = new Map<string, string[]>();
  const parents = new Map<string, string[]>();
  for (const edge of edges) {
    children.set(edge.source, [...(children.get(edge.source) ?? []), edge.target]);
    parents.set(edge.target, [...(parents.get(edge.target) ?? []), edge.source]);
  }
  // If another branch reaches a descendant, keep that node and everything
  // below it visible so collapsing this node cannot erase another path.
  const protectedIds = new Set<string>();
  const queue: string[] = [];
  for (const id of candidates) {
    if ((parents.get(id) ?? []).some((parent) => parent !== startId && !candidates.has(parent))) {
      protectedIds.add(id);
      queue.push(id);
    }
  }
  while (queue.length) {
    const parent = queue.shift()!;
    for (const child of children.get(parent) ?? []) {
      if (candidates.has(child) && !protectedIds.has(child)) { protectedIds.add(child); queue.push(child); }
    }
  }
  return new Set([...candidates].filter((id) => !protectedIds.has(id)));
}

export { nodeWidth, nodeHeight };
