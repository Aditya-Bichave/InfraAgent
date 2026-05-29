import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from app.api import routes_diagnosis, routes_approval
from app.db.database import init_db
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler()]
)
logger = logging.getLogger("infraagent")

app = FastAPI(
    title="InfraAgent API",
    description="Multi-Agent AI DevOps Diagnostic System API",
    version="1.0.0"
)

# CORS configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)

# Initialize database tables on startup
@app.on_event("startup")
def on_startup():
    logger.info("Initializing SQLite Database...")
    init_db()
    logger.info("SQLite Database initialized.")

# API endpoints
app.include_router(routes_diagnosis.router, prefix="/api", tags=["Diagnosis"])
app.include_router(routes_approval.router, prefix="/api", tags=["Approval"])

# Serve frontend
web_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "web")

# Create web directory if it doesn't exist
if not os.path.exists(web_dir):
    os.makedirs(web_dir)

@app.get("/")
def get_dashboard():
    index_path = os.path.join(web_dir, "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    return {"message": "InfraAgent API online. Dashboard folder is empty."}

# Mount static web assets if they exist
app.mount("/", StaticFiles(directory=web_dir, html=True), name="web")
