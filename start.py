#!/usr/bin/env python3
"""
Quick start script for Conversation Agent Reply API
"""
import uvicorn
import os
import sys
from pathlib import Path

def main():
    """Start the API server"""
    print("🚀 Starting Conversation Agent Reply API...")
    print("📚 API Documentation will be available at: http://localhost:8000/docs")
    print("🔍 Health check available at: http://localhost:8000/health")
    print("📋 Request schema at: http://localhost:8000/schema/request")
    print("📋 Response schema at: http://localhost:8000/schema/response")
    print()
    
    # Ensure we're in the right directory
    project_root = Path(__file__).parent
    os.chdir(project_root)
    
    # Add project root to Python path
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    
    try:
        uvicorn.run(
            "app.main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n👋 Shutting down API server...")
    except Exception as e:
        print(f"❌ Error starting server: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
