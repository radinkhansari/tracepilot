"""Optional local graph for retrieval and evidence-gated reasoning."""
from typing import TypedDict

from tracepilot.domain import Evidence, Hypothesis, Incident
from tracepilot.investigation import Report, investigate
from tracepilot.reasoning import propose_hypotheses


class InvestigationState(TypedDict, total=False):
    incident: Incident
    evidence: tuple[Evidence, ...]
    report: Report
    hypotheses: tuple[Hypothesis, ...]


def build_workflow(generate=None, *, embed=None, rerank=None):
    from langgraph.graph import END, START, StateGraph
    from langsmith import tracing_context

    def retrieve(state: InvestigationState):
        return {"report": investigate(state["incident"], state["evidence"],
                                      embed=embed, rerank=rerank)}

    def route(state: InvestigationState):
        if generate is None or state["report"].status == "insufficient_evidence":
            return "finish"
        return "reason"

    def hypothesize(state: InvestigationState):
        return {"hypotheses": propose_hypotheses(state["incident"], state["report"], generate)}

    builder = StateGraph(InvestigationState)
    builder.add_node("retrieve", retrieve)
    builder.add_node("reason", hypothesize)
    builder.add_edge(START, "retrieve")
    builder.add_conditional_edges("retrieve", route, {"reason": "reason", "finish": END})
    builder.add_edge("reason", END)
    graph = builder.compile()

    def run(incident, evidence) -> tuple[Report, tuple[Hypothesis, ...]]:
        with tracing_context(enabled=False):
            result = graph.invoke({"incident": incident, "evidence": evidence})
        return result["report"], result.get("hypotheses", ())

    return run
