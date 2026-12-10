from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import (
    admin,
    auth,
    budget,
    categories,
    export,
    goals,
    import_jobs,
    insights,
    me,
    reminders,
    transactions,
)

app = FastAPI(title="AntiSpend API", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api/v1")
app.include_router(me.router, prefix="/api/v1")
app.include_router(budget.router, prefix="/api/v1")
app.include_router(goals.router, prefix="/api/v1")
app.include_router(categories.router, prefix="/api/v1")
app.include_router(transactions.router, prefix="/api/v1")
app.include_router(insights.router, prefix="/api/v1")
app.include_router(reminders.router, prefix="/api/v1")
app.include_router(export.router, prefix="/api/v1")
app.include_router(import_jobs.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"ok": True}