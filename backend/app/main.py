from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from prometheus_fastapi_instrumentator import Instrumentator
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import settings
from app.rate_limit import limiter
from app.routers import (
    admin,
    auth,
    budget,
    categories,
    category_budgets,
    cron,
    events,
    export,
    goals,
    import_jobs,
    insights,
    me,
    push,
    reminders,
    transactions,
)

app = FastAPI(title="AntiSpend API", version="0.1.0")
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
Instrumentator(excluded_handlers=["/health", "/metrics"]).instrument(app).expose(
    app, include_in_schema=False,
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    csp = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'"
    if request.url.path in {"/docs", "/redoc"}:
        csp = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; "
            "script-src 'self' https://cdn.jsdelivr.net 'unsafe-inline'; "
            "style-src 'self' https://cdn.jsdelivr.net https://fonts.googleapis.com 'unsafe-inline'; "
            "font-src https://fonts.gstatic.com; img-src 'self' data: https://fastapi.tiangolo.com"
        )
    response.headers["Content-Security-Policy"] = csp
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response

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
app.include_router(category_budgets.router, prefix="/api/v1")
app.include_router(goals.router, prefix="/api/v1")
app.include_router(categories.router, prefix="/api/v1")
app.include_router(transactions.router, prefix="/api/v1")
app.include_router(insights.router, prefix="/api/v1")
app.include_router(reminders.router, prefix="/api/v1")
app.include_router(export.router, prefix="/api/v1")
app.include_router(import_jobs.router, prefix="/api/v1")
app.include_router(events.router, prefix="/api/v1")
app.include_router(push.router, prefix="/api/v1")
app.include_router(cron.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")


@app.get("/health")
async def health():
    return {"ok": True}