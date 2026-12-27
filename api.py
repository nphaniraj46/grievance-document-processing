import base64
from contextlib import asynccontextmanager
import os
from pathlib import Path
import sqlite3
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from processing import clean, extract, local_summary
from remote import summarize
from train import ROOT, dataset, fit
from storage import Store


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ImageInput(Input):
    data: str = Field(max_length=6990508)


class Complaint(Input):
    text: str = Field(min_length=1, max_length=6000)
    source: Literal["OCR", "Manual"] = "Manual"


class Review(Input):
    decision: str
    notes: str = Field(default="", max_length=500)


class Permission(Input):
    consent: StrictBool


def create_app(path: Path = ROOT / "runtime/cases.sqlite3"):
    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(path)
        app.state.model = fit(*dataset())
        yield

    app = FastAPI(title="Grievance desk", lifespan=lifespan, docs_url=None, redoc_url=None)

    @app.exception_handler(sqlite3.Error)
    async def storage_error(request, exc):
        return JSONResponse(status_code=503, content={"detail": "Database unavailable. Check disk space and write access, then retry."})

    @app.exception_handler(LookupError)
    async def missing(request, exc):
        return JSONResponse(status_code=404, content={"detail": "Case not found. Refresh the queue."})

    @app.get("/cases")
    def cases():
        return {"items": app.state.store.all(), "labels": app.state.model.classes_.tolist(),
                "configured": bool(os.getenv("LLM_API_KEY") and os.getenv("LLM_MODEL"))}

    @app.post("/ocr")
    def ocr(image: ImageInput):
        try:
            return {"text": extract(base64.b64decode(image.data, validate=True))}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/cases", status_code=201)
    def submit(item: Complaint):
        if not any(c.isalpha() for c in clean(item.text)):
            raise HTTPException(422, "Enter a grievance containing words.")
        return app.state.store.submit(app.state.model, item.source, item.text)

    @app.post("/cases/{case_id}/review")
    def review(case_id: int, item: Review):
        if item.decision not in [*app.state.model.classes_, "Other"]:
            raise HTTPException(422, "Choose a supported category or Other.")
        return app.state.store.review(case_id, item.decision, item.notes)

    @app.post("/cases/{case_id}/summary")
    def external(case_id: int, permission: Permission):
        if not permission.consent:
            raise HTTPException(400, "Explicit consent required for this case.")
        item = app.state.store.get(case_id)
        summary, method = summarize(item["body"], local_summary(item["body"]), consent=True)
        return app.state.store.update_summary(case_id, summary, method)

    return app


app = create_app()
