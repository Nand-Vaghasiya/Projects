"""Local demonstration adapter. Do not expose this unauthenticated API to the internet."""
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, StrictInt
from ledger import Ledger, Conflict


class Command(BaseModel):
    model_config = ConfigDict(extra='forbid')
    action: str
    order: str | None = None
    items: dict[str, StrictInt] | None = None


def create_app(filename='warehouse.db'):
    ledger = Ledger(filename)
    app = FastAPI(title='Stockbook')
    app.get('/inventory')(ledger.inventory)
    app.get('/discrepancies')(ledger.audit)

    @app.post('/commands')
    def execute(body: Command, idempotency_key: str = Header()):
        try:
            return ledger.apply(idempotency_key, **body.model_dump())
        except Conflict as exc:
            raise HTTPException(409, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    return app
