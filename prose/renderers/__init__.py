"""Per-theory deterministic prose renderers for Template-First Cascade."""

from __future__ import annotations

from collections.abc import Callable

from prose.prose_params import ProseParameters
from prose.renderers.binary_clause_logic import render as render_binary_clause_logic
from prose.renderers.bipartite_vertex_cover import (
    render as render_bipartite_vertex_cover,
)
from prose.renderers.critical_path_scheduling import (
    render as render_critical_path_scheduling,
)
from prose.renderers.pair_exclusion import render as render_pair_exclusion
from prose.renderers.parallel_workflow_cover import (
    render as render_parallel_workflow_cover,
)
from prose.renderers.step_precedence import render as render_step_precedence
from prose.renderers.temporal_clause_logic import render as render_temporal_clause_logic
from prose.renderers.weighted_exclusion import render as render_weighted_exclusion

RendererFn = Callable[[dict, ProseParameters, dict[str, str], dict | None], str]

RENDERERS: dict[str, RendererFn] = {
    "pair_exclusion": render_pair_exclusion,
    "step_precedence": render_step_precedence,
    "critical_path_scheduling": render_critical_path_scheduling,
    "bipartite_vertex_cover": render_bipartite_vertex_cover,
    "weighted_exclusion": render_weighted_exclusion,
    "parallel_workflow_cover": render_parallel_workflow_cover,
    "binary_clause_logic": render_binary_clause_logic,
    "temporal_clause_logic": render_temporal_clause_logic,
}
