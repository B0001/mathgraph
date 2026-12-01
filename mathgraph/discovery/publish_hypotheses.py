"""
CLI tool for publishing structural conjectures and hypotheses from graph discovery pipelines.
Emits ranked hypotheses.json with provenance paths, confidence scores, and verification metadata.
"""

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Collection, Dict, List, Optional, Sequence
import networkx as nx

from ..recall import collapse
from .analogy_mapper import map_structural_analogies
from .gap_detector import detect_missing_prerequisite_bridges
from .homology_holes import detect_topological_voids
from .hypothesis_verifier import verify_hypotheses
from .schema import HypothesisCandidate


def graph_from_json(g: Dict[str, Any], sources: Optional[Collection[str]] = None) -> nx.DiGraph:
    """The prerequisite DiGraph of a `mathgraph graph --json` dict.

    Collapsed to statements exactly as mathgraph.recall does (proofs credited
    to the statement they prove). Edges point prerequisite -> dependent: a
    statement that \\uses or \\refs X gets the edge X -> statement. Only
    statements touching a kept edge become nodes. `sources` restricts the
    depends_on edges kept ({"uses"} for a blueprint's authored \\uses graph);
    None keeps every depends_on edge."""
    _, edges = collapse(g, set(sources) if sources else None)
    G = nx.DiGraph()
    G.add_edges_from((dst, src) for src, dst in sorted(edges))
    return G


def load_graph(graph_path: str, sources: Optional[Collection[str]] = None) -> nx.DiGraph:
    """Read a `mathgraph graph --json` file (see graph_from_json)."""
    with open(graph_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    if not (isinstance(data, dict) and 'nodes' in data and 'edges' in data):
        raise ValueError(f'{graph_path}: not `mathgraph graph --json` output '
                         '(expected an object with "nodes" and "edges")')
    G = graph_from_json(data, sources)
    G.name = Path(graph_path).stem
    return G


def run_discovery_pipeline(
    graph: nx.DiGraph,
    include_bridges: bool = True,
    include_voids: bool = True,
    include_analogies: bool = True,
    verify: bool = True,
    top_k: Optional[int] = None,
) -> List[HypothesisCandidate]:
    """Execute full discovery engine over DAG and return ranked verified hypotheses."""
    all_candidates: List[HypothesisCandidate] = []

    # 1. Missing prerequisite bridges
    if include_bridges:
        bridge_candidates = detect_missing_prerequisite_bridges(graph)
        if verify:
            verified_bridges = verify_hypotheses(bridge_candidates, graph)
            all_candidates.extend(verified_bridges)
        else:
            all_candidates.extend(bridge_candidates)

    # 2. Topological voids / homology holes
    if include_voids:
        void_candidates = detect_topological_voids(graph)
        all_candidates.extend(void_candidates)

    # 3. Cross-domain structural analogies
    if include_analogies:
        analogy_candidates = map_structural_analogies(graph)
        all_candidates.extend(analogy_candidates)

    # Global ranking by confidence
    all_candidates.sort(key=lambda c: c.confidence, reverse=True)
    if top_k is not None:
        all_candidates = all_candidates[:top_k]

    return all_candidates


def publish_hypotheses(
    graph: Optional[nx.DiGraph] = None,
    graph_path: Optional[str] = None,
    out_path: str = 'hypotheses.json',
    top_k: Optional[int] = 50,
    verify: bool = True,
    sources: Optional[Collection[str]] = None,
    include_benchmark_detectors: bool = True,
) -> List[Dict[str, Any]]:
    """Generate hypotheses for `graph` (or the `mathgraph graph --json` file at
    `graph_path`), write them to `out_path`, and return the records."""
    if graph is None:
        if not graph_path:
            raise ValueError('publish_hypotheses needs a graph or a graph_path')
        graph = load_graph(graph_path, sources)
    if not nx.is_directed_acyclic_graph(graph):
        cycle = nx.find_cycle(graph)
        raise ValueError(f'dependency graph has a cycle: {cycle}')

    candidates = run_discovery_pipeline(
        graph=graph, verify=verify, top_k=top_k,
        include_bridges=include_benchmark_detectors,
        include_analogies=include_benchmark_detectors,
    )
    records: List[Dict[str, Any]] = [
        {
            'source_node': c.source_node,
            'target_node': c.target_node,
            'hypothesis_type': c.hypothesis_type,
            'confidence': c.confidence,
            'metadata': c.metadata,
        }
        for c in candidates
    ]
    out_file = Path(out_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(records, f, indent=2)
    return records


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description='Publish structural conjectures and hypotheses')
    parser.add_argument('graph', help="a `mathgraph graph --json` file "
                        "(e.g. mathgraph graph --no-align --json g.json paper/*.tex)")
    parser.add_argument('--uses-only', action='store_true',
                        help='keep only \\uses edges (a blueprint\'s authored graph); default keeps \\ref too')
    parser.add_argument('--out', type=str, default='hypotheses.json', help='Output JSON path')
    parser.add_argument('--top-k', type=int, default=50, help='Max number of hypotheses to output')
    parser.add_argument('--no-verify', dest='verify', action='store_false', help='Skip verification stage')
    parser.add_argument('--include-benchmark-detectors', action='store_true',
                        help='include bridge and analogy detectors for historical reproduction')
    args = parser.parse_args(argv)
    try:
        results = publish_hypotheses(
            graph_path=args.graph,
            out_path=args.out,
            top_k=args.top_k,
            verify=args.verify,
            sources={'uses'} if args.uses_only else None,
            include_benchmark_detectors=args.include_benchmark_detectors,
        )
    except (OSError, ValueError) as e:
        print(f'publish_hypotheses: error: {e}', file=sys.stderr)
        return 2
    print(f'Successfully published {len(results)} hypotheses to {args.out}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
