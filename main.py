from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from config import settings
from database import Base, engine
import models  # noqa: F401
from routers import ai, categories, contacts, debts, savings, summary, transactions, wallets
from schemas import RootRes


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    await engine.dispose()


app = FastAPI(
    title="Titania API",
    version=settings.app_version,
    debug=settings.debug,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(wallets.router)
app.include_router(savings.router)
app.include_router(categories.router)
app.include_router(transactions.router)
app.include_router(contacts.router)
app.include_router(debts.router)
app.include_router(summary.router)
app.include_router(ai.router)


@app.get("/", response_model=RootRes, tags=["Health"])
async def root():
    return {"msg": "Titania API running. Docs: /docs", "version": settings.app_version}