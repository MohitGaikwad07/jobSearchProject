from langgraph.graph import END, START, StateGraph

from app.agents.email_agent import email_generation_node
from app.agents.extraction_agent import job_extraction_node
from app.agents.input_agent import input_processing_node
from app.agents.research_agent import company_research_node
from app.agents.resume_agent import resume_selection_node
from app.agents.state import JobPilotState


def _should_retry_email(state: JobPilotState) -> str:
    draft = state.get("email_draft") or {}
    quality = draft.get("quality_checks") or {}
    retries = int(state.get("quality_retries") or 0)
    # Allow at most 1 automatic regeneration if critical checks fail
    if not quality.get("passed", True) and retries < 2 and draft.get("provider") not in {None, "deterministic-writer"}:
        return "retry_email"
    return "done"


def build_jobpilot_graph():
    graph = StateGraph(JobPilotState)

    graph.add_node("input_processing", input_processing_node)
    graph.add_node("job_extraction", job_extraction_node)
    graph.add_node("resume_selection", resume_selection_node)
    graph.add_node("company_research", company_research_node)
    graph.add_node("email_generation", email_generation_node)

    graph.add_edge(START, "input_processing")
    graph.add_edge("input_processing", "job_extraction")
    graph.add_edge("job_extraction", "resume_selection")
    graph.add_edge("resume_selection", "company_research")
    graph.add_edge("company_research", "email_generation")
    graph.add_conditional_edges(
        "email_generation",
        _should_retry_email,
        {
            "retry_email": "email_generation",
            "done": END,
        },
    )

    return graph.compile()


jobpilot_workflow = build_jobpilot_graph()
