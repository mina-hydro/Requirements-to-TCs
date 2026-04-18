from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

from agent.state import AgentState
from agent.nodes import (
    fetch_requirement_node,
    review_requirement_node,
    generate_tcs_node,
    refine_tcs_node,
    post_to_jira_node,
)


def build_graph():
    builder = StateGraph(AgentState)

    builder.add_node("fetch_requirement", fetch_requirement_node)
    builder.add_node("review_requirement", review_requirement_node)
    builder.add_node("generate_tcs", generate_tcs_node)
    builder.add_node("refine_tcs", refine_tcs_node)
    builder.add_node("post_to_jira", post_to_jira_node)

    builder.set_entry_point("fetch_requirement")
    builder.add_edge("fetch_requirement", "review_requirement")
    builder.add_edge("review_requirement", "generate_tcs")
    builder.add_edge("generate_tcs", "post_to_jira")
    builder.add_edge("refine_tcs", "post_to_jira")
    builder.add_edge("post_to_jira", END)

    memory = MemorySaver()

    graph = builder.compile(
        checkpointer=memory,
        interrupt_before=["generate_tcs", "post_to_jira"],
    )

    return graph


graph = build_graph()
