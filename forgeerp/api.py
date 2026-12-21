from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, model_validator

import engine


class Command(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    token: UUID
    action: Literal["create", "receive", "build", "reserve", "cancel", "ship", "pay"]
    order: int | None = Field(None, gt=0, le=2147483647)
    quote: int | None = Field(None, ge=0)
    customer: str | None = Field(None, min_length=1, max_length=80)
    sku: str | None = Field(None, max_length=12)
    units: int | None = Field(None, ge=1, le=10000)

    @model_validator(mode="after")
    def check_fields(self):
        if self.action == "create":
            if not (self.customer and self.sku and self.units):
                raise ValueError("Provide customer, product and quantity.")
        elif not self.order:
            raise ValueError("Provide an order number.")
        return self


@asynccontextmanager
async def lifespan(app):
    engine.initialize()
    yield


app = FastAPI(title="ForgeERP", lifespan=lifespan)


@app.get("/api/desk")
def desk():
    return engine.snapshot()


@app.post("/api/commands")
def apply(cmd: Command):
    try:
        return engine.command(cmd.token, cmd.model_dump(exclude={"token"}, exclude_none=True))
    except engine.Conflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


app.mount("/", StaticFiles(directory=Path(__file__).with_name("web"), html=True))
