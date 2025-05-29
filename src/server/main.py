from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
import uvicorn
from pathlib import Path

app = FastAPI()

# Set up templates
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))

@app.get("/", response_class=HTMLResponse)
async def get_home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.post("/refresh-db")
async def refresh_db():
    # TODO: Implement your database refresh logic here
    return {"status": "success", "message": "Database refresh completed"}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
