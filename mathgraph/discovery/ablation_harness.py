"""Edge-ablation harness: seeded edge masking and Recall@2N.

No graphs live here. The textbook DAGs the unit tests use (Judson, Virginia
SOL) are test fixtures in tests/fixtures/ablation_harness.py; real inputs are
`mathgraph graph --json` files (see publish_hypotheses.load_graph).
"""

import random
from typing import Any, List, Optional, Sequence, Set, Tuple

import networkx as nx


def _normalize_edge(edge: Any) -> Tuple[str, str]:
    """(source, target) strings from a tuple, a dict, or a HypothesisCandidate."""
    if hasattr(edge, 'source_node') and hasattr(edge, 'target_node'):
        return (str(edge.source_node), str(edge.target_node))
    if isinstance(edge, (list, tuple)) and len(edge) >= 2:
        return (str(edge[0]), str(edge[1]))
    if isinstance(edge, dict) and 'source_node' in edge and 'target_node' in edge:
        return (str(edge['source_node']), str(edge['target_node']))
    raise TypeError(f'Cannot normalize edge of type {type(edge)}: {edge}')


def mask_prerequisite_edges(
    G: nx.DiGraph,
    n: int = 20,
    seed: int = 42
) -> Tuple[nx.DiGraph, List[Tuple[str, str]]]:
    """Remove n edges of the DAG G, chosen by a seeded shuffle, skipping any
    edge whose removal would disconnect G (weakly). Returns (G_masked, masked)."""
    if not nx.is_directed_acyclic_graph(G):
        raise ValueError('Input graph G must be a directed acyclic graph (DAG)')
    if not nx.is_weakly_connected(G):
        raise ValueError('Input graph G must be weakly connected')
    if n < 0:
        raise ValueError('n must be non-negative')
    if n == 0:
        return G.copy(), []

    rng = random.Random(seed)
    G_masked = G.copy()
    # sort before shuffling so the draw does not depend on insertion order
    candidates = sorted(G_masked.edges(), key=lambda e: (str(e[0]), str(e[1])))
    rng.shuffle(candidates)

    masked: List[Tuple[str, str]] = []
    for u, v in candidates:
        if len(masked) >= n:
            break
        G_masked.remove_edge(u, v)
        if nx.is_weakly_connected(G_masked):
            masked.append((str(u), str(v)))
        else:
            G_masked.add_edge(u, v)

    if len(masked) < n:
        raise ValueError(
            f'Could only mask {len(masked)} edges while preserving weak connectivity (requested {n})'
        )
    return G_masked, masked


def compute_recall_at_2n(
    masked_edges: Sequence[Any],
    predictions: Sequence[Any],
    k: Optional[int] = None
) -> float:
    """Fraction of masked edges among the first k predictions (k defaults to
    2 * len(masked_edges)). Edges are ordered pairs. Empty masked set -> 1.0."""
    if not masked_edges:
        return 1.0
    target_k = 2 * len(masked_edges) if k is None else k
    masked_set: Set[Tuple[str, str]] = {_normalize_edge(e) for e in masked_edges}
    top_k_preds = {_normalize_edge(e) for e in predictions[:target_k]}
    return float(len(masked_set & top_k_preds) / len(masked_set))


def compute_recall_at_k(masked_edges: Sequence[Any], predictions: Sequence[Any], k: int) -> float:
    """compute_recall_at_2n with an explicit k."""
    return compute_recall_at_2n(masked_edges, predictions, k=k)


class AblationHarness:
    """Mask n edges of `dag` once (seeded) and score rankings against them."""

    def __init__(self, dag: nx.DiGraph, n: int = 20, seed: int = 42):
        if dag is None:
            raise ValueError('AblationHarness needs a DAG')
        self.original_dag = dag.copy()
        self.dag_name = dag.name or 'custom'
        self.n = n
        self.seed = seed
        self.ablated_dag, self.masked_edges = mask_prerequisite_edges(
            self.original_dag, n=n, seed=seed
        )

    def evaluate_recall_at_2n(self, predictions: Sequence[Any]) -> float:
        return compute_recall_at_2n(self.masked_edges, predictions, k=2 * self.n)

    def evaluate_recall(self, predictions: Sequence[Any], k: Optional[int] = None) -> float:
        return compute_recall_at_2n(self.masked_edges, predictions, k=k)


__all__ = [
    'mask_prerequisite_edges',
    'compute_recall_at_2n',
    'compute_recall_at_k',
    'AblationHarness',
]
