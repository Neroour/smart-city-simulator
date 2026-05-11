"""City-wide KPI computation, including the composite City Health Score."""
from __future__ import annotations
from dataclasses import dataclass


@dataclass
class KPIs:
    avg_commute_min: float = 0.0
    infra_coverage_pct: float = 100.0
    avg_response_min: float = 0.0
    waste_efficiency_pct: float = 100.0
    budget_utilization_pct: float = 0.0
    city_health_score: float = 100.0


# How much each active event subtracts from the City Health Score.
# This guarantees firing events ALWAYS lowers health, even if subsystems
# absorb the damage gracefully (e.g. utilities re-route around outages).
EVENT_STRESS = {
    "Major Flood": 18.0,
    "Power Outage": 10.0,
    "Rush Hour": 8.0,
    "Festival": 6.0,
    "Sanitation Strike": 9.0,
}


def compute_kpis(transport, utilities, emergency, waste, resources, active_events=None) -> KPIs:
    """Aggregates metrics from all subsystems into a single composite Health Score.
    
    Time Complexity: O(A) where A is the number of active events (due to stress penalty loop),
    since reading pre-computed subsystem metrics takes O(1).
    """
    k = KPIs()
    k.avg_commute_min = round(transport.last_avg_commute, 2)
    k.infra_coverage_pct = round(utilities.coverage_pct, 1)
    k.avg_response_min = round(emergency.avg_response_minutes(), 2)
    k.waste_efficiency_pct = round(waste.collection_efficiency, 1)
    k.budget_utilization_pct = round(resources.utilization, 1)

    # City Health Score: weighted normalization to [0, 100].
    # We invert "lower is better" KPIs (commute, response).
    commute_score = max(0.0, 100.0 - k.avg_commute_min * 4)            # 0 min => 100; 25 min => 0
    response_score = max(0.0, 100.0 - k.avg_response_min * 12)         # 0 min => 100; ~8 min => 0
    coverage_score = k.infra_coverage_pct
    waste_score = k.waste_efficiency_pct
    budget_score = min(100.0, k.budget_utilization_pct)

    weights = (0.20, 0.20, 0.25, 0.20, 0.15)
    score = (
        weights[0] * commute_score +
        weights[1] * response_score +
        weights[2] * coverage_score +
        weights[3] * waste_score +
        weights[4] * budget_score
    )

    # Subtract a stress penalty for every active event. This is what makes
    # the score react predictably to every Flood / Outage / Strike click.
    if active_events:
        for ev, _remaining in active_events:
            score -= EVENT_STRESS.get(ev.name, 5.0)

    k.city_health_score = round(max(0.0, min(100.0, score)), 1)
    return k
