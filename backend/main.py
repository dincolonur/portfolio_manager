import os
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware

from app.database import engine, Base
from app.routes import accounts, positions, transactions, portfolio, brokers

# Create all DB tables on startup
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Portfolio Manager API",
    description="Stock portfolio tracker — Robinhood, E*TRADE, Fidelity",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register API routers
app.include_router(accounts.router)
app.include_router(positions.router)
app.include_router(transactions.router)
app.include_router(portfolio.router)
app.include_router(brokers.router)

# Serve the frontend SPA from /frontend
FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")

if os.path.isdir(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=os.path.join(FRONTEND_DIR, "static")), name="static")

    @app.get("/", include_in_schema=False)
    @app.get("/{full_path:path}", include_in_schema=False)
    def serve_spa(full_path: str = ""):
        # All non-API routes return index.html (SPA routing)
        if full_path.startswith("api/") or full_path.startswith("docs") or full_path.startswith("openapi"):
            from fastapi.responses import JSONResponse
            return JSONResponse({"detail": "Not Found"}, status_code=404)
        index = os.path.join(FRONTEND_DIR, "index.html")
        if os.path.isfile(index):
            return FileResponse(index)
        return {"message": "Portfolio Manager API is running. Frontend not found."}
