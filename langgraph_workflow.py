from langgraph.graph import StateGraph, START, END, MessagesState
from langgraph.prebuilt import ToolNode, tools_condition

from tools import tools

from agents import (
    check_resume_node,
    review_resume_node,
    write_resume_node,
    final_node,
)


# ==================================================
# GRAPH
# ==================================================

graph = StateGraph(MessagesState)


# ==================================================
# ADD AGENT NODES
# ==================================================

graph.add_node("check_resume", check_resume_node)
graph.add_node("review_resume", review_resume_node)
graph.add_node("write_resume", write_resume_node)
graph.add_node("final", final_node)


# ==================================================
# ADD TOOL NODES
# ==================================================

graph.add_node("check_tools", ToolNode(tools))
graph.add_node("review_tools", ToolNode(tools))
graph.add_node("write_tools", ToolNode(tools))


# ==================================================
# ENTRY POINT
# ==================================================

graph.add_edge(START, "check_resume")


# ==================================================
# CHECK RESUME ROUTING
# ==================================================

graph.add_conditional_edges(
    "check_resume",
    tools_condition,
    {
        "tools": "check_tools",
        "__end__": "review_resume",
    },
)

graph.add_edge("check_tools", "check_resume")


# ==================================================
# REVIEW RESUME ROUTING
# ==================================================

graph.add_conditional_edges(
    "review_resume",
    tools_condition,
    {
        "tools": "review_tools",
        "__end__": "write_resume",
    },
)

graph.add_edge("review_tools", "review_resume")


# ==================================================
# WRITE RESUME ROUTING
# ==================================================

graph.add_conditional_edges(
    "write_resume",
    tools_condition,
    {
        "tools": "write_tools",
        "__end__": "final",
    },
)

graph.add_edge("write_tools", "write_resume")


# ==================================================
# FINAL
# ==================================================

graph.add_edge("final", END)


# ==================================================
# COMPILE
# ==================================================

app = graph.compile()