from langgraph.graph import (
    END,
    START,
    StateGraph,
)

from app.agent_core.nodes import (
    clarification_route_node,
    general_route_node,
    rag_and_tool_route_node,
    rag_route_node,
    route_message_node,
    select_route,
    tool_route_node,
)
from app.agent_core.state import AgentState


def build_agent_router_graph():
    """Build and compile the EngagePilot routing graph."""

    graph_builder = StateGraph(
        AgentState
    )

    graph_builder.add_node(
        "route_message",
        route_message_node,
    )

    graph_builder.add_node(
        "general",
        general_route_node,
    )

    graph_builder.add_node(
        "tool",
        tool_route_node,
    )

    graph_builder.add_node(
        "rag",
        rag_route_node,
    )

    graph_builder.add_node(
        "rag_and_tool",
        rag_and_tool_route_node,
    )

    graph_builder.add_node(
        "clarification",
        clarification_route_node,
    )

    graph_builder.add_edge(
        START,
        "route_message",
    )

    graph_builder.add_conditional_edges(
        "route_message",
        select_route,
        {
            "general": "general",
            "tool": "tool",
            "rag": "rag",
            "rag_and_tool": "rag_and_tool",
            "clarification": "clarification",
        },
    )

    graph_builder.add_edge(
        "general",
        END,
    )

    graph_builder.add_edge(
        "tool",
        END,
    )

    graph_builder.add_edge(
        "rag",
        END,
    )

    graph_builder.add_edge(
        "rag_and_tool",
        END,
    )

    graph_builder.add_edge(
        "clarification",
        END,
    )

    return graph_builder.compile()


agent_router_graph = build_agent_router_graph()