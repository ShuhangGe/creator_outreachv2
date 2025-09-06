"""
Agent API routes
"""
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import JSONResponse
import jsonschema
from typing import Dict, Any
from app.services.agent_service import AgentService
from app.core.schemas import SchemaValidator
from app.core.exceptions import ConversationAgentException

router = APIRouter()
agent_service = AgentService()
validator = SchemaValidator()


@router.post("/ai/agent/reply")
async def agent_reply(request: Request) -> JSONResponse:
    """
    Main conversation agent endpoint
    """
    try:
        # Get raw JSON data
        raw_data = await request.json()
        
        # Process request
        response_data = await agent_service.process_request(raw_data)
        
        # Return response with appropriate status code
        status_code = 200 if response_data.get('ok') else 400
        return JSONResponse(content=response_data, status_code=status_code)
        
    except jsonschema.ValidationError as e:
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "error": {
                    "code": "INVALID_INPUT",
                    "message": f"Schema validation error: {e.message}"
                }
            }
        )
    except ConversationAgentException as e:
        return JSONResponse(
            status_code=400,
            content={
                "ok": False,
                "error": {
                    "code": "AGENT_ERROR",
                    "message": str(e)
                }
            }
        )
    except Exception as e:
        return JSONResponse(
            status_code=500,
            content={
                "ok": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": f"Internal server error: {str(e)}"
                }
            }
        )


@router.get("/health")
async def health_check() -> Dict[str, Any]:
    """
    Health check endpoint
    """
    return agent_service.health_check()


@router.get("/schema/request")
async def get_request_schema() -> Dict[str, Any]:
    """
    Get request schema
    """
    try:
        return validator.request_schema
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load request schema: {str(e)}")


@router.get("/schema/response")
async def get_response_schema() -> Dict[str, Any]:
    """
    Get response schema
    """
    try:
        return validator.response_schema
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to load response schema: {str(e)}")


@router.post("/validate/request")
async def validate_request_data(request: Request) -> Dict[str, Any]:
    """
    Validate request data against schema
    """
    try:
        raw_data = await request.json()
        validator.validate_request(raw_data)
        return {
            "valid": True,
            "message": "Request data is valid"
        }
    except jsonschema.ValidationError as e:
        return {
            "valid": False,
            "error": e.message,
            "path": list(e.path) if e.path else []
        }
    except Exception as e:
        return {
            "valid": False,
            "error": str(e)
        }


@router.post("/validate/response")
async def validate_response_data(request: Request) -> Dict[str, Any]:
    """
    Validate response data against schema
    """
    try:
        raw_data = await request.json()
        validator.validate_response(raw_data)
        return {
            "valid": True,
            "message": "Response data is valid"
        }
    except jsonschema.ValidationError as e:
        return {
            "valid": False,
            "error": e.message,
            "path": list(e.path) if e.path else []
        }
    except Exception as e:
        return {
            "valid": False,
            "error": str(e)
        }
