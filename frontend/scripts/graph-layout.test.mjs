import assert from "node:assert/strict";
import test from "node:test";
import { readFile } from "node:fs/promises";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const ts = require("typescript");

const source = await readFile(new URL("../src/components/graph-layout.ts", import.meta.url), "utf8");
const compiled = ts.transpileModule(source, { compilerOptions: { module: ts.ModuleKind.ES2022, target: ts.ScriptTarget.ES2022 } }).outputText;
const { collapsibleDescendantIds, dependencyPathIds, descendantIds, graphLayout, relatedNodeIds } = await import(`data:text/javascript;base64,${Buffer.from(compiled).toString("base64")}`);

function graph(size = 12) {
  const nodes = Array.from({ length: size }, (_, index) => ({
    id: `node-${index}`,
    position: { x: 0, y: 0 },
    data: { label: `package-${index}`, depth: Math.floor(index / 3) },
  }));
  const edges = Array.from({ length: size - 1 }, (_, index) => ({ id: `edge-${index}`, source: `node-${index}`, target: `node-${index + 1}` }));
  return { nodes, edges };
}

test("layered layout separates connected packages into deterministic topology-based layers", async () => {
  const { nodes, edges } = graph();
  const first = await graphLayout(nodes, edges, "layered");
  const second = await graphLayout(nodes, edges, "layered");
  assert.deepEqual(first, second);
  assert.ok(first[0].x < first[3].x);
  assert.notDeepEqual(first[0], first[1]);
});

test("force and radial layouts return finite, meaningfully distinct positions", async () => {
  const { nodes, edges } = graph();
  const force = await graphLayout(nodes, edges, "force");
  const radial = await graphLayout(nodes, edges, "radial", "node-5");
  assert.ok(force.every(({ x, y }) => Number.isFinite(x) && Number.isFinite(y)));
  assert.ok(radial.every(({ x, y }) => Number.isFinite(x) && Number.isFinite(y)));
  assert.notDeepEqual(force, radial);
  assert.deepEqual(radial[5], { x: 0, y: 0 });
});

test("graph traversals handle cycles and preserve connected relationships", () => {
  const { nodes, edges } = graph(4);
  edges.push({ id: "cycle", source: "node-3", target: "node-1" });
  assert.deepEqual([...descendantIds("node-1", edges)].sort(), ["node-2", "node-3"].sort());
  assert.equal(relatedNodeIds("node-2", edges, nodes.map((node) => node.id)).size, 4);
  assert.equal(dependencyPathIds("node-2", edges, nodes.map((node) => node.id)).size, 4);
});

test("dependency path highlighting excludes unrelated sibling branches", () => {
  const edges = [
    { id: "ab", source: "a", target: "b" },
    { id: "bc", source: "b", target: "c" },
    { id: "bd", source: "b", target: "d" },
    { id: "de", source: "d", target: "e" },
  ];
  assert.deepEqual([...dependencyPathIds("c", edges, ["a", "b", "c", "d", "e"])].sort(), ["a", "b", "c"].sort());
});

test("collapsing a shared dependency preserves the alternate path", () => {
  const edges = [
    { id: "a", source: "root-a", target: "shared" },
    { id: "b", source: "root-b", target: "shared" },
    { id: "c", source: "shared", target: "leaf" },
  ];
  assert.deepEqual([...collapsibleDescendantIds("root-a", edges)], []);
  assert.deepEqual([...collapsibleDescendantIds("shared", edges)], ["leaf"]);
});

test("all layouts scale to 500 graph nodes without invalid coordinates", async () => {
  const { nodes, edges } = graph(500);
  for (const mode of ["layered", "force", "radial"]) {
    const points = await graphLayout(nodes, edges, mode, "node-250");
    assert.equal(points.length, 500);
    assert.ok(points.every(({ x, y }) => Number.isFinite(x) && Number.isFinite(y)));
  }
});
