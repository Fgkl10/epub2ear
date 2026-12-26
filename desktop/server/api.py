"""The JSON API, version 1 (D-032): every book operation, for the web page and the Android app alike.

Routes are thin: they read the request, call the app's context (context.py: drafts, jobs, library, ...) and return the
models below, which are the written contract (served as /openapi.json and /docs). Refusals are always JSON
{"detail": "...", "code": "..."} with the status code: clients check the code and only show the text (D-057). FastAPI's
own 422 (a missing or wrong field) has a list as its detail and no code.
Uploads are multipart; every other body is JSON. A breaking change goes into a new /api/v2, never into v1.
Every route needs the pairing token unless the request comes from the PC itself (D-037, server/auth.py).
"""
from __future__ import annotations

import socket
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from ..core.normalize import OCR_LANGS, OCR_MODES
from . import auth, network
from .context import AppContext, Ctx
from .errors import ServiceError
from .library import zip_stream
from .status import DraftStage, DraftStatus, ErrorCode, JobStatus

API_VERSION = 1
PREFIX = f"/api/v{API_VERSION}"


class Error(BaseModel):
    detail: str = Field(description="What went wrong, in English, to show to the user")
    code: ErrorCode = Field(description="What a client checks (D-057)")


router = APIRouter(prefix=PREFIX, dependencies=[Depends(auth.require_pairing)],
                   responses={401: {"model": Error,
                                    "description": "Not paired: no or wrong token from another device"}})


# ---------------------------------------------------------------- models

class Address(BaseModel):
    address: str = Field(description="An IPv4 address of the PC, a typed host name, or [IPv6]")
    adapter: str = Field(description="The network adapter's name (e.g. \"ZeroTier Virtual Port\"), \"typed\", or \"\"")
    url: str = Field(description="http://address:port")
    pair_url: str = Field(description="url + /#token=… : what the QR code holds")
    qr_svg: str | None = Field(description="QR code of pair_url as SVG, or null")


class VoiceDetail(BaseModel):
    id: str
    gender: Literal["female", "male"]
    accent: Literal["us", "gb"] | None = Field(description="English voices: American or British")
    name: str | None = Field(description="The voice's own name ('Heart'); null for a numbered voice")
    number: int | None = Field(description="A numbered voice's number (Kokoro v1.1-zh's zf_001 = 1)")
    traits: list[Literal["low", "high", "slow", "fast"]] = Field(
        description="Measured, relative to the voices of the same model, language and gender: pitch low/high, "
                    "pace slow/fast; none for the middle third (D-046)")


class VoiceLanguage(BaseModel):
    code: Literal["en", "zh"]
    voices: list[str]
    default_voice: str
    voice_details: list[VoiceDetail] = Field(description="The same voices, in the same order, with what to call "
                                                         "them (D-046). A voice of unknown gender (a Piper own "
                                                         "voice, D-050) is left out: clients show its id")


class Info(BaseModel):
    api_version: int
    version: str = Field(description="The version of epub2ear this server started with, such as 0.8.0 or "
                                     "0.8.0-9-gc1eb469, or \"unknown\" (D-063). Only to show: check api_version")
    name: str = Field(description="The PC's host name")
    url: str = Field(description="The address the phone connects to by default (the local one, or --advertise)")
    qr_svg: str | None = Field(description="QR code to pair a phone at url (holds the token), or null")
    urls: list[Address] = Field(description="Every address of the PC, the default first, each with its own QR code. "
                                            "Empty with --host 127.0.0.1: no phone can connect (D-066)")
    voices: list[str] = Field(description="Every voice, all languages (apps before D-043 read only this)")
    default_voice: str = Field(description="The English default voice")
    languages: list[VoiceLanguage] = Field(description="The voices by the language they speak (D-043)")
    ocr_modes: list[str]
    ocr_langs: list[str] = Field(description="Languages a scan can be read in (D-054): en, zh")
    ocr_assets: dict[str, str] = Field(description="Scan language -> the id to use in /engines/{id}/assets for its "
                                                   "OCR engine. Only the ones installed from Settings (D-056)")


class AssetFact(BaseModel):
    key: str | None = Field(description="An i18n key of the web page, filled with params; null: show text")
    params: dict
    text: str


class AssetRow(BaseModel):
    id: str
    language: Literal["en", "zh"] | None = Field(description="Rows are grouped by language; null: no heading")
    voice: VoiceDetail | None = Field(description="A voice: named like the voice lists name it")
    label_key: str | None = Field(description="Else the label: an i18n key filled with label_params")
    label_params: dict
    facts: list[AssetFact]
    size_bytes: int | None
    link: str | None = Field(description="More about it (a model card), shown as link_key")
    link_key: str | None
    installed: bool = Field(description="Downloaded; for a toggle group: ticked")
    installing: bool
    removing: bool = Field(description="A slow delete is running: no install or delete meanwhile")
    done_bytes: int = Field(description="Downloaded so far, while installing")
    total_bytes: int
    status_key: str | None = Field(description="What it is doing now (an install step, deleting): an i18n key "
                                                  "filled with status_params")
    status_params: dict
    error: str | None = Field(description="Why the last download failed")
    installable: bool = Field(description="False when it is set up outside the app: no Download")
    deletable: bool = Field(description="False for a file the user put there themselves")
    in_use: bool = Field(description="It is working right now: Delete would be refused")
    hearable: bool = Field(description="▶ plays GET /voices/{id}/sample")
    voices: list[str] = Field(description="The voices it provides: deleting it is refused while a conversion uses one")
    scan_languages: list[str] = Field(description="The scan languages it reads: deleting it is refused while such a "
                                                  "scan is being cleaned")


class AssetGroup(BaseModel):
    id: str
    kind: Literal["download", "toggle"] = Field(description="download: Download / Delete and progress per row; "
                                                            "toggle: a tick per row (POST ticks, DELETE unticks)")
    title_key: str
    about_key: str
    status_key: str | None = Field(description="A line under the about text, filled with status_params")
    status_params: dict
    confirm_delete_key: str | None = Field(description="Ask before DELETE, filled with {id}")
    assets: list[AssetRow]


class EngineAssets(BaseModel):
    engine: str
    groups: list[AssetGroup] = Field(description="Empty when the engine has nothing to manage (or isn't installed)")


class TtsBackend(BaseModel):
    id: str
    name: str
    available: bool = Field(description="False when it can't be used now (Azure without its key, D-048)")
    reason: str | None = Field(description="Why it can't be used, else null")
    note_key: str | None = Field(None, description="An i18n key the page shows while this engine is picked or "
                                                      "not set up (Azure's privacy and cost note)")


class TtsSetting(BaseModel):
    backend: str = Field(description="The TTS backend in use (D-045)")
    backends: list[TtsBackend] = Field(description="The backends this server can use")
    fixed_by: str | None = Field(description='"--tts", "EPUB2EAR_TTS" or the old "EBOOK_AUDIO_TTS" when one of '
                                                "them chose the backend at server start: it can't be changed here then")


class TtsChoice(BaseModel):
    model_config = ConfigDict(extra="forbid")
    backend: str


class Report(BaseModel):
    source: str
    method: str
    language: str = Field("en", description="\"en\" or \"zh\", detected from the text (D-042)")
    chapters: list[tuple[str, int]] = Field(description="(title, characters) per chapter")
    removed: list[tuple[str, str]] = Field(description="(reason, first characters) per removed part")
    unconfirmed: list[str] = Field(description="Contents entries with no matching heading")
    notes: list[str]
    checks: list[str] = Field(description="Things to look at by hand before converting")


class DraftActions(BaseModel):
    """What can be done with the draft now: the buttons to show. The routes check the same rules (rules.py)."""
    convert: bool = Field(description="Convert in one step, with default_chapters: ready, and something is new")
    approve: bool = Field(description="POST …/approve with any chapters, also ones converted before")
    cancel: bool
    review: bool
    listen: bool = Field(description="Open its library book, book_id")
    discard: bool


class Draft(BaseModel):
    # Defaults cover draft.json files written by older versions (e.g. no "ocr" before D-030).
    id: str
    file: str = Field("", description="The uploaded file's name")
    source: str = ""
    status: DraftStatus
    message: str = ""
    done: int = Field(0, description="Progress while cleaning (scanned pages read)")
    total: int = 0
    auto: bool = Field(False, description="Converts right after cleaning, with no review stop")
    voice: str = ""
    speed: float = 1.0
    ocr: str = "auto"
    ocr_lang: str = Field("en", description="The language the scan is read in (D-054)")
    error: str | None = None
    created: float = 0
    chapters: int = 0
    checks: int = 0
    job_id: str | None = None
    book_id: str | None = Field(None, description="The library book, set when a conversion is approved")
    source_sha1: str = ""
    last_chapters: list[int] | None = Field(None, description="The chapters of the last approval (null = all)")
    converted: list[int] = Field([], description="1-based chapters already in the library book with this text")
    stage: DraftStage = Field(description="The list to show it in: cleaning (or failed), ready (to convert), or "
                                          "converting (also converted)")
    default_chapters: list[int] = Field(description="The 1-based chapters a conversion takes unless the user picks "
                                                    "others: the ones not converted yet; after an interrupted or "
                                                    "failed run, only those it was doing. Send them to …/approve")
    actions: DraftActions


class DraftDetail(Draft):
    report: Report | None = Field(description="The cleaning report; null until cleaned")
    book_voice: str | None = Field(None, description="The library book's voice (latest conversion), or null")
    book_speed: float | None = None
    start_voice: str | None = Field(description="The voice to start the picker on: the library book's, or its "
                                                   "language's default when that one can't read it. null: "
                                                   "ask /voices/start with the voices the client remembers")
    start_speed: float | None = Field(description="The library book's speed; null: the client's remembered speed")


class DraftCreated(BaseModel):
    draft_id: str


class CleanedCreated(BaseModel):
    draft_id: str
    job_id: str


class Chapter(BaseModel):
    index: int
    title: str
    paragraphs: list[str]


class Replaced(BaseModel):
    chapters: int


class ApproveRequest(BaseModel):
    voice: str | None = Field(None, description="Defaults to the voice chosen at upload")
    speed: float | None = Field(None, description="0.5 to 2.0; defaults to the speed chosen at upload")
    chapters: list[int] | None = Field(
        None, description="1-based chapter numbers to convert into the book's library entry, replacing those chapters "
                          "and keeping the others; null, or all of them, converts every chapter")


class JobCreated(BaseModel):
    job_id: str


class JobActions(BaseModel):
    cancel: bool


class Job(BaseModel):
    id: str
    file: str
    voice: str
    speed: float
    status: JobStatus
    done: int = Field(description="Sentences made so far")
    total: int = Field(description="Sentences in the book (0 until known)")
    message: str
    book_id: str | None
    error: str | None
    created: float
    draft_id: str | None
    chapters: list[int] | None = Field(None, description="The 1-based chapters it converts (null = all)")
    visible: bool = Field(description="Worth showing: not ended, failed, or queued in the last 10 minutes")
    actions: JobActions


class BookSummary(BaseModel):
    id: str
    title: str
    author: str | None = ""
    cover: str | None = Field(None, description="File name of the cover under /files/, or null")
    voice: str | None
    complete: bool = Field(description="True when every chapter of the book is converted (D-035)")
    chapters: int = Field(description="Chapters converted so far")
    chapters_total: int | None = Field(None, description="Chapters in the book (null when not known, D-059)")
    converting: bool = Field(False, description="A conversion for this book is queued or running")
    duration_ms: int
    size_bytes: int
    created: float


class Sentence(BaseModel):
    model_config = ConfigDict(extra="allow")
    i: int
    p: int = Field(description="Paragraph number in the chapter")
    text: str
    start_ms: int
    end_ms: int | None = None


class BookChapter(BaseModel):
    model_config = ConfigDict(extra="allow")
    index: int = Field(description="Position in this list")
    number: int = Field(description="1-based chapter number in the cleaned book (D-035)")
    title: str
    audio: str = Field(description="File name of the chapter's .m4a under /files/")
    duration_ms: int
    size_bytes: int = Field(description="Size of the .m4a; with updated_ms, tells a phone its copy is stale (D-038)")
    updated_ms: int = Field(description="When the .m4a was written (epoch milliseconds). A re-converted chapter "
                                        "keeps its file name, so compare this with the downloaded copy")
    sentences: list[Sentence]


class Book(BaseModel):
    """The manifest (book.json). Download a book by fetching each chapter's audio file (HTTP Range works; add
    ?download=1 for a readable file name)."""
    model_config = ConfigDict(extra="allow")
    id: str
    title: str
    author: str | None = ""
    cover: str | None = None
    voice: str | None = None
    speed: float | None = None
    language: str = Field("en", description="\"en\" or \"zh\"")
    complete: bool = False
    created: float = 0
    duration_ms: int = 0
    chapters: list[BookChapter]


class Ok(BaseModel):
    ok: bool = True


ERRORS: dict[int | str, dict[str, Any]] = {400: {"model": Error}, 404: {"model": Error}, 409: {"model": Error}}
UPLOAD_ERRORS: dict[int | str, dict[str, Any]] = {
    **ERRORS, 413: {"model": Error, "description": "Larger than --max-upload-mb (D-066, limits.py)"}}


async def service_error(_request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, ServiceError)  # create_app() registers it for these only
    return JSONResponse({"detail": str(exc), "code": exc.code}, status_code=exc.status)


def _upload_name(file: UploadFile) -> str:
    return Path((file.filename or "book").replace("\\", "/")).name


def _address(ctx: AppContext, host: str, adapter: str, port: int) -> dict:
    pair = network.pair_url(host, port, ctx.tokens.token())
    return {"address": host, "adapter": adapter, "url": network.base_url(host, port), "pair_url": pair,
            "qr_svg": network.qr_svg(pair)}


# ---------------------------------------------------------------- server

@router.get("/info", response_model=Info, tags=["server"])
def info(ctx: Ctx) -> dict:
    """Server facts for the page and the app. Holds the pairing token (in each QR code), so it needs pairing too."""
    addresses = [] if ctx.this_pc_only else network.phone_addresses(ctx.advertise)
    urls = [_address(ctx, a["address"], a["adapter"], ctx.port) for a in addresses]
    return {"api_version": API_VERSION, "version": ctx.version, "name": socket.gethostname(),
            "url": urls[0]["url"] if urls else network.base_url("localhost", ctx.port),
            "qr_svg": urls[0]["qr_svg"] if urls else None, "urls": urls,
            "ocr_modes": list(OCR_MODES), "ocr_langs": list(OCR_LANGS), "ocr_assets": ctx.assets.ocr_owners(),
            **ctx.speech.voices()}


@router.get("/engines/{engine}/assets", response_model=EngineAssets, responses={404: {"model": Error}},
            tags=["server"])
def engine_assets(ctx: Ctx, engine: str) -> dict:
    """What a TTS engine, or an OCR engine from /info's ocr_assets, lets the user download, delete or tick in
    Settings (D-052, D-056): models, voices, the Chinese OCR. Poll it while a row is installing or removing."""
    return ctx.assets.groups(engine)


@router.post("/engines/{engine}/assets/{asset}", response_model=EngineAssets, responses=ERRORS, tags=["server"])
def install_asset(ctx: Ctx, engine: str, asset: str) -> dict:
    """Start a download (poll GET to follow it), or tick a voice. Nothing happens when it is there already.
    400 when the engine can't (not installed, or set up outside the app), 409 while another download, or a delete of
    the same asset, runs."""
    return ctx.assets.install(engine, asset)


@router.delete("/engines/{engine}/assets/{asset}", response_model=EngineAssets, responses=ERRORS, tags=["server"])
def delete_asset(ctx: Ctx, engine: str, asset: str) -> dict:
    """Delete a download, or untick a voice. A large one can take a minute or two. 409 while it installs, while a
    conversion uses one of its voices or while a scan it reads is being cleaned; 400 when the engine refuses (a
    language's last offered voice, a voice file the user put there, an OCR set up outside the app)."""
    return ctx.assets.delete(engine, asset)


@router.get("/settings/tts", response_model=TtsSetting, tags=["server"])
def tts_setting(ctx: Ctx) -> dict:
    """The TTS backend in use and the ones on offer (D-045)."""
    return ctx.speech.setting()


@router.put("/settings/tts", response_model=TtsSetting, responses=ERRORS, tags=["server"])
def set_tts(ctx: Ctx, choice: TtsChoice) -> dict:
    """Use another TTS backend from now on (kept across restarts). 409 while a conversion is queued or running, or
    when --tts / EPUB2EAR_TTS chose it. Voices of the old backend give way to the new one's defaults."""
    return ctx.speech.choose(choice.backend)


@router.post("/session", response_model=Ok, tags=["server"])
def session(ctx: Ctx, response: Response) -> dict:
    """For a paired browser: sets the cookie that its audio, covers and downloads need (D-067). Apps send the header
    with those requests too, and don't need this."""
    auth.set_cookie(response, ctx.tokens.token())
    return {"ok": True}


@router.get("/qr", response_model=Address, responses=ERRORS, tags=["server"])
def qr(ctx: Ctx, address: str = Query(description="A host name, IPv4 or [IPv6] address, optional :port")) -> dict:
    """A pairing QR code for an address typed by hand (e.g. a ZeroTier or VPN address the PC doesn't list)."""
    host, port = network.parse_address(address, ctx.port)
    return _address(ctx, host, "typed", port)


class StartVoice(BaseModel):
    language: str = Field(description="The language to show: the one asked for, or the engine's first language when it "
                                      "has no voice for it")
    voice: str = Field(description="The voice to show. Empty when the engine has no voices")


@router.get("/voices/start", response_model=StartVoice, responses={503: {"model": Error}}, tags=["server"])
def start_voice(ctx: Ctx, lang: str = Query(description="The language picked, or the book's: en or zh"),
                prefer: Annotated[list[str] | None, Query(
                    description="Voices the client would like, the best first: the book's, then the ones it "
                                "remembers. Any language")] = None) -> dict:
    """The voice a picker shows for a language (D-078): the first of `prefer` that is offered and speaks it, else the
    language's default."""
    return ctx.speech.start_voice(lang, prefer or [])


class SavedSamples(BaseModel):
    count: int = Field(description="Voice samples kept on the PC")
    bytes: int


@router.get("/voices/samples", response_model=SavedSamples, tags=["server"])
def saved_samples(ctx: Ctx) -> dict:
    """The voice samples kept on the PC (each is made on its first ▶, then reused)."""
    return ctx.samples.saved()


@router.delete("/voices/samples", response_model=SavedSamples, tags=["server"])
def delete_samples(ctx: Ctx) -> dict:
    """Delete the kept voice samples → what is left (nothing). The next ▶ of each voice makes it again."""
    return ctx.samples.delete()


@router.get("/voices/{voice}/sample", response_class=FileResponse, responses={404: {"model": Error}},
            tags=["server"])
def voice_sample(ctx: Ctx, voice: str) -> FileResponse:
    """About 5 s of the voice reading one fixed sentence (audio/mp4). The first one loads the model (~10 s)."""
    return FileResponse(ctx.samples.get(voice), media_type="audio/mp4")


# ---------------------------------------------------------------- drafts: clean and review

@router.post("/drafts", response_model=DraftCreated, responses=UPLOAD_ERRORS, tags=["drafts"])
def create_draft(ctx: Ctx, file: UploadFile = File(...), voice: str | None = Form(None), speed: float = Form(1.0),
                 auto: bool = Form(False), ocr: str = Form("auto"), ocr_lang: str = Form("en")) -> dict:
    """Upload an .epub, .azw3, .mobi, .pdf or .txt to clean. auto=true converts right after cleaning, with no review stop.
    ocr (PDF only): auto, always or never. ocr_lang: the language of a scanned book, en or zh (D-054)."""
    draft = ctx.drafts.create(file.file, _upload_name(file), auto, voice, speed, ocr, ocr_lang)
    return {"draft_id": draft["id"]}


@router.post("/drafts/cleaned", response_model=CleanedCreated, responses=UPLOAD_ERRORS, tags=["drafts"])
def create_cleaned(ctx: Ctx, file: UploadFile = File(...), voice: str | None = Form(None),
                   speed: float = Form(1.0)) -> dict:
    """Upload a book that is already cleaned (a .std.epub from the CLI or Sigil); it converts right away."""
    draft = ctx.drafts.create_cleaned(file.file, _upload_name(file), voice, speed)
    return {"draft_id": draft["id"], "job_id": draft["job_id"]}


@router.get("/drafts", response_model=list[Draft], tags=["drafts"])
def list_drafts(ctx: Ctx) -> list[dict]:
    return ctx.drafts.public()


@router.get("/drafts/{draft_id}", response_model=DraftDetail, responses=ERRORS, tags=["drafts"])
def get_draft(ctx: Ctx, draft_id: str) -> dict:
    return ctx.drafts.detail(draft_id)


@router.get("/drafts/{draft_id}/chapters/{n}", response_model=Chapter, responses=ERRORS, tags=["drafts"])
def get_draft_chapter(ctx: Ctx, draft_id: str, n: int) -> dict:
    """The text of one cleaned chapter (0-based), to review before converting."""
    return ctx.drafts.chapter(draft_id, n)


@router.get("/drafts/{draft_id}/std.epub", response_class=FileResponse, responses=ERRORS, tags=["drafts"])
def download_std(ctx: Ctx, draft_id: str) -> FileResponse:
    """The cleaned book, to edit in Sigil."""
    path, name = ctx.drafts.std_path(draft_id)
    return FileResponse(path, media_type="application/epub+zip", filename=name)


@router.put("/drafts/{draft_id}/std.epub", response_model=Replaced, responses=UPLOAD_ERRORS, tags=["drafts"])
def replace_std(ctx: Ctx, draft_id: str, file: UploadFile = File(...)) -> dict:
    """Replace the cleaned book with a version edited in Sigil; the book keeps its library id."""
    return {"chapters": ctx.drafts.replace_std(draft_id, file.file)}


@router.post("/drafts/{draft_id}/approve", response_model=JobCreated, responses=ERRORS, tags=["drafts"])
def approve(ctx: Ctx, draft_id: str, body: ApproveRequest | None = None) -> dict:
    """Convert the cleaned book. Converting a done draft again resumes from the cached sentences."""
    body = body or ApproveRequest()
    return {"job_id": ctx.drafts.approve(draft_id, body.voice, body.speed, body.chapters)["id"]}


@router.post("/drafts/{draft_id}/cancel", response_model=Job, responses=ERRORS, tags=["drafts"])
def cancel_draft(ctx: Ctx, draft_id: str) -> dict:
    """Stop the draft's queued or running conversion (same as POST /jobs/{job_id}/cancel with its job_id).
    The draft goes back to review. 409 if it isn't converting."""
    return ctx.drafts.cancel(draft_id)


@router.delete("/drafts/{draft_id}", response_model=Ok, responses=ERRORS, tags=["drafts"])
def delete_draft(ctx: Ctx, draft_id: str) -> dict:
    """Discard the upload and its cleaned version (a converted book stays in the library)."""
    ctx.drafts.delete(draft_id)
    return {"ok": True}


# ---------------------------------------------------------------- jobs: conversion progress

@router.get("/jobs", response_model=list[Job], tags=["jobs"])
def list_jobs(ctx: Ctx) -> list[dict]:
    """Conversions since the server started, newest first."""
    return ctx.jobs.public()


@router.get("/jobs/{job_id}", response_model=Job, responses={404: {"model": Error}}, tags=["jobs"])
def get_job(ctx: Ctx, job_id: str) -> dict:
    return ctx.jobs.get(job_id)


@router.post("/jobs/{job_id}/cancel", response_model=Job, responses=ERRORS, tags=["jobs"])
def cancel_job(ctx: Ctx, job_id: str) -> dict:
    """Stop a queued or running conversion. Finished chapters and cached sentences are kept, so approving the
    draft again resumes. 409 if the job has already ended."""
    return ctx.jobs.cancel(job_id)


# ---------------------------------------------------------------- library

@router.get("/books", response_model=list[BookSummary], tags=["library"])
def list_books(ctx: Ctx) -> list[dict]:
    return ctx.library.books()


@router.get("/books/{book_id}", response_model=Book, responses={404: {"model": Error}, 409: {"model": Error}},
            tags=["library"])
def get_book(ctx: Ctx, book_id: str) -> dict:
    return ctx.library.read(book_id)


@router.get("/books/{book_id}/files/{name}", response_class=FileResponse,
            responses={404: {"model": Error}, 409: {"model": Error}},
            tags=["library"])
def get_file(ctx: Ctx, book_id: str, name: str,
             download: bool = Query(False, description="Send as an attachment with a readable file name, "
                                                       "e.g. \"Book Title - Ch 01 - Chapter Title.m4a\"")
             ) -> FileResponse:
    """A chapter's audio (.m4a) or the cover. Supports HTTP Range, so downloads resume and players seek.

    Without `download` the file is served inline (no Content-Disposition), for players and <img>.
    """
    path = ctx.library.file(book_id, name)
    if download:
        return FileResponse(path, filename=ctx.library.download_name(book_id, name),
                            content_disposition_type="attachment")
    return FileResponse(path)


@router.get("/books/{book_id}/download", response_class=StreamingResponse,
            responses={200: {"content": {"application/zip": {}}}, 404: {"model": Error}, 409: {"model": Error}},
            tags=["library"])
def download_book(ctx: Ctx, book_id: str) -> StreamingResponse:
    """The chapters converted so far and the cover in one zip, "Book Title.zip" (D-074). It is made while it is sent,
    so there is no Content-Length and no Range: to resume a download, fetch the files one by one.

    409 if a chapter's audio is missing or no chapter is converted."""
    name, files = ctx.library.download_files(book_id)
    return StreamingResponse(zip_stream(files), media_type="application/zip",
                             headers={"Content-Disposition": f"attachment; filename*=utf-8''{quote(name, safe='')}"})


@router.delete("/books/{book_id}", response_model=Ok, responses={404: {"model": Error}, 409: {"model": Error}},
               tags=["library"])
def delete_book(ctx: Ctx, book_id: str) -> dict:
    """Delete a book folder. 409 while a conversion of the book is queued or running: cancel it first."""
    ctx.library.delete(book_id)
    return {"ok": True}
