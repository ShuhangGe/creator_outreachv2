"""
Conversation agent workflow
"""
from typing import Dict, Any
from langgraph.graph import StateGraph, END
from app.langgraph.state import AgentState
from app.langgraph.nodes.input_validation import input_validation_node
from app.langgraph.nodes.context_enrichment import context_enrichment_node
from app.langgraph.nodes.status_router import status_router_node
from app.langgraph.nodes.content_analysis import content_analysis_node
from app.langgraph.nodes.decision import decision_node
from app.langgraph.nodes.template_selector import template_selector_node
from app.langgraph.nodes.message_generator import message_generator_node
from app.langgraph.nodes.content_safety import content_safety_node
from app.langgraph.nodes.output_assembly import output_assembly_node
from app.langgraph.nodes.error_handler import error_handler_node


def create_conversation_workflow() -> StateGraph:
    """
    Create the conversation agent workflow graph
    """
    # Create the workflow graph
    workflow = StateGraph(AgentState)
    
    # Add nodes
    workflow.add_node("input_validation", input_validation_node)
    workflow.add_node("context_enrichment", context_enrichment_node)
    workflow.add_node("status_router", status_router_node)
    workflow.add_node("content_analysis", content_analysis_node)
    workflow.add_node("decision", decision_node)
    workflow.add_node("template_selector", template_selector_node)
    workflow.add_node("message_generator", message_generator_node)
    workflow.add_node("content_safety", content_safety_node)
    workflow.add_node("output_assembly", output_assembly_node)
    workflow.add_node("error_handler", error_handler_node)
    
    # Set entry point
    workflow.set_entry_point("input_validation")
    
    # Add edges based on next_node or error conditions
    workflow.add_conditional_edges(
        "input_validation",
        should_continue_or_error,
        {
            "continue": "context_enrichment",
            "error": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "context_enrichment",
        should_continue_or_error,
        {
            "continue": "status_router",
            "error": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "status_router",
        should_continue_or_error,
        {
            "continue": "content_analysis",
            "error": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "content_analysis",
        should_continue_or_error,
        {
            "continue": "decision",
            "error": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "decision",
        should_continue_or_error,
        {
            "continue": "template_selector",
            "error": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "template_selector",
        should_continue_or_error,
        {
            "continue": "message_generator",
            "error": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "message_generator",
        should_continue_or_error,
        {
            "continue": "content_safety",
            "error": "error_handler"
        }
    )
    
    workflow.add_conditional_edges(
        "content_safety",
        should_continue_or_error,
        {
            "continue": "output_assembly",
            "error": "error_handler"
        }
    )
    
    # Final nodes lead to END
    workflow.add_edge("output_assembly", END)
    workflow.add_edge("error_handler", END)
    
    return workflow


def should_continue_or_error(state: AgentState) -> str:
    """
    Determine if workflow should continue or handle error
    """
    if state.get('error'):
        return "error"
    elif state.get('should_continue', True):
        return "continue"
    else:
        return "error"


def compile_workflow() -> StateGraph:
    """
    Compile the workflow for execution
    """
    workflow = create_conversation_workflow()
    return workflow.compile()
