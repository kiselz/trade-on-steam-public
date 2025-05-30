from fastapi import FastAPI, Request, HTTPException, Form, Depends
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn
from pathlib import Path
from ..config import get_config
from typing import Annotated
from ..utils import run_refresh_script, is_script_running

app = FastAPI()

config = get_config()

# Set up templates
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

# Global variables for attempt tracking
CORRECT_PASSWORD = config["server"]["password"]
failed_attempts = 0
is_blocked = False

async def verify_password(
    request: Request,
    password: Annotated[str, Form()]
) -> None:
    global failed_attempts, is_blocked
    
    # Get client IP address
    client_ip = request.client.host if request.client else None
    
    # Check if request is from localhost
    if not client_ip or client_ip not in ["127.0.0.1", "localhost", "::1"]:
        raise HTTPException(
            status_code=403,
            detail="Access denied. Only localhost requests are allowed."
        )
    
    # Check if blocked
    if is_blocked:
        raise HTTPException(
            status_code=403,
            detail="Access blocked due to too many failed attempts. Please restart the server."
        )
    
    # Check password
    if password != CORRECT_PASSWORD:
        failed_attempts += 1
        if failed_attempts >= 3:
            is_blocked = True
            raise HTTPException(
                status_code=403,
                detail="Too many failed attempts. Access blocked until server restart."
            )
        raise HTTPException(
            status_code=401,
            detail=f"Invalid password. {3 - failed_attempts} attempts remaining."
        )
    
    # Reset failed attempts on successful password
    failed_attempts = 0


@app.get("/", response_class=HTMLResponse)
async def get_home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/refresh-steam-db")
async def refresh_steam_db(
    _: Annotated[None, Depends(verify_password)]
):
    try:
        # Start the refresh script
        if not run_refresh_script():
            raise HTTPException(
                status_code=409,  # Conflict
                detail="Refresh script is already running"
            )
        
        return {
            "status": "success", 
            "message": "Steam database refresh script started"
        }
    except HTTPException as he:
        # Re-raise HTTP exceptions (like the 409 Conflict for already running)
        raise he
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Failed to start refresh script: {str(e)}"
        )

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
