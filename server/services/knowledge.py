"""Retrieve and cite reviewed extracts from public UTH documents."""

from datetime import date
from functools import lru_cache
import json
import logging
from pathlib import Path
import re
from typing import Literal
from urllib.parse import urldefrag

from fastapi import HTTPException
from pydantic import BaseModel, Field

from server.services.ai_provider import AIUnavailable, ask_model
from server.services.chat_privacy import check_chat_input, normalized_chat_text
from server.services.knowledge_manifest import validate_manifest
from server.services.schedule_dates import vietnam_today


MANIFEST = Path(__file__).resolve().parents[1] / "knowledge" / "sources.json"
logger = logging.getLogger(__name__)
ScopeKey = Literal["cohort", "program", "term"]

TOPICS = {
    "student_certificate": r"giay (?:xac nhan|chung nhan) (?:sinh vien|dang theo hoc|dang hoc)|student (?:status|enrollment|enrolment) certificate",
    "library": r"(?:thu vien (?:so|uth)|opac|tra cuu (?:sach|tai lieu)|muon sach|(?:uth|digital) library|library catalog)",
    "certificate_support": r"(?:thu tuc|giay xac nhan|support request).*(?:chat luong cao|\bclc\b)|(?:chat luong cao|\bclc\b).*(?:thu tuc|giay xac nhan|support request)",
    "registration": r"dang ky (?:hoc phan|tin chi)|course registration|register for courses|hoc lai",
    "academic_rules": (r"canh bao hoc vu|quy che dao tao|dieu kien tot nghiep|dieu kien du thi|hoc phi|bao luu ket qua"
                       r"|rut hoc phan|chuan dau ra|hoc bong|academic probation|graduation requirements|tuition|scholarship"),
}
PROGRAMS = {
    "clc": r"chat luong cao|\bclc\b|high-quality program",
    "english": r"hoan toan tieng anh|english-taught|\biec\b",
    "standard": r"chinh quy|standard program",
    "part_time": r"vua lam vua hoc|part-time",
}
COHORT = re.compile(r"\b(?:khoa|cohort|intake)\s*(?:20)?([0-9]{2})\b")
TERM = re.compile(r"\b(?:hoc ky|semester)\s*(1|2|3|phu)\b[^.!?]{0,25}\b(20\d{2})\s*[-/]\s*(20\d{2})\b")


class Passage(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,79}$")
    topic: str = Field(min_length=1)
    facet: str = Field(min_length=1)
    value: str = Field(min_length=1)
    locator: str = Field(min_length=1, max_length=120)
    page: int | None = Field(default=None, ge=1)
    keywords: list[str] = Field(default_factory=list)
    vi: str = Field(min_length=1, max_length=600)
    en: str = Field(min_length=1, max_length=600)


class Source(BaseModel):
    id: str
    title: str
    issuer: str
    url: str
    collected_on: date
    issued_on: date | None = None
    effective_on: date | None = None
    valid_through: date | None = None
    document_number: str | None = None
    applicability: str
    version: str = Field(min_length=1)
    status: Literal["guidance", "current", "unverified", "superseded"]
    scopes: dict[ScopeKey, list[str]] = Field(default_factory=dict)
    passages: list[Passage] = Field(min_length=1)

    def citation(self, passage):
        url = self.url.strip()
        if passage.page:
            url = f"{urldefrag(url).url}#page={passage.page}"
        return {"title": self.title, "url": url, "issuer": self.issuer, "locator": passage.locator,
                "version": self.version, "applicability": self.applicability, "status": self.status,
                "documentNumber": self.document_number, "collectedOn": self.collected_on.isoformat(),
                "issuedOn": self.issued_on.isoformat() if self.issued_on else None,
                "effectiveOn": self.effective_on.isoformat() if self.effective_on else None}


@lru_cache(maxsize=1)
def load_sources(path=MANIFEST):
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        errors = validate_manifest(payload)
        if errors:
            raise ValueError("Invalid source manifest")
        sources = tuple(Source.model_validate(item) for item in payload)
        ids = [passage.id for source in sources for passage in source.passages]
        if len(set(ids)) != len(ids):
            raise ValueError("Duplicate knowledge passage ID")
        for source in sources:
            for passage in source.passages:
                check_chat_input(passage.vi, "vi")
                check_chat_input(passage.en, "en")
        return sources
    except (OSError, ValueError, HTTPException) as error:
        logger.warning("Unable to use public knowledge manifest (%s)", type(error).__name__)
        return ()


def _topic(text):
    if re.search(TOPICS["certificate_support"], text):
        return "certificate_support"
    for topic, pattern in TOPICS.items():
        if re.search(pattern, text):
            return topic
    if re.search(r"\buth\b", text) and re.search(
        r"\b(?:de thi chinh thuc|noi dung thi|de cuong|cau truc (?:de thi|danh gia)"
        r"|official exam (?:content|papers?|questions?)|course syllabus|assessment structure)\b", text,
    ):
        return "uth_course_material"
    if re.search(r"\buth\b", text) and re.search(r"\b(?:quy dinh|quy che|thu tuc|regulation|policy|procedure)\b", text):
        return "other_uth_policy"
    return None


def _audience(text, topic):
    audience = {}
    cohorts = {f"20{value}" for value in COHORT.findall(text)}
    programs = {name for name, pattern in PROGRAMS.items() if re.search(pattern, text)}
    if programs - {"standard"}:
        programs.discard("standard")
    terms = {f"{number}:{start}-{end}" for number, start, end in TERM.findall(text)}
    if topic == "certificate_support" and not programs:
        programs.add("clc")
    for key, values in (("cohort", cohorts), ("program", programs), ("term", terms)):
        if len(values) > 1:
            return None
        if values:
            audience[key] = next(iter(values))
    return audience


def _candidates(sources, topic, audience, today):
    applicable, missing = [], set()
    for source in sources:
        if source.status not in {"current", "guidance"}:
            continue
        if ((source.issued_on and source.issued_on > today) or (source.effective_on and source.effective_on > today)
                or (source.valid_through and source.valid_through < today)):
            continue
        if any(key in audience and audience[key] not in values for key, values in source.scopes.items()):
            continue
        passages = [(source, item) for item in source.passages if item.topic == topic]
        if passages:
            required = source.scopes.keys() - audience.keys()
            if required:
                missing.update(required)
            else:
                applicable.extend(passages)
    return applicable, missing


def _conflicting(candidates):
    values = {}
    for _, passage in candidates:
        values.setdefault(passage.facet, set()).add(passage.value)
    return {facet for facet, options in values.items() if len(options) > 1}


def _select_passages(question, language, candidates):
    normalized = normalized_chat_text(question)
    ranked = sorted(candidates, key=lambda item: sum(normalized_chat_text(keyword) in normalized
                                                     for keyword in item[1].keywords), reverse=True)[:3]
    if len(ranked) == 1:
        return ranked
    excerpts = [{"id": item.id, "excerpt": getattr(item, language)} for _, item in ranked]
    prompt = ('Select the relevant excerpt IDs to answer the question. Use only the supplied excerpts. '
              'Return only a JSON object with a non-empty "ids" array, ordered by relevance. '
              'Do not return an answer, links, or any other fields.\n'
              + json.dumps({"question": question, "excerpts": excerpts}, ensure_ascii=False))
    try:
        reply = ask_model(prompt, json_mode=True)
        selection = json.loads(reply.text)
        ids = selection.get("ids") if isinstance(selection, dict) and set(selection) == {"ids"} and not reply.calls else None
        by_id = {item.id: (source, item) for source, item in ranked}
        if isinstance(ids, list) and 1 <= len(ids) <= len(by_id) and all(isinstance(key, str) and key in by_id for key in ids):
            return [by_id[key] for key in dict.fromkeys(ids)]
    except (AIUnavailable, ValueError):
        pass
    return ranked


def knowledge_answer(question, language, *, sources=None, today=None):
    """Return app-written content and citations, or None for non-UTH questions."""
    text = normalized_chat_text(question)
    topic = _topic(text)
    if topic is None:
        return None
    english = language == "en"
    audience = _audience(text, topic)
    if audience is None:
        return ("Which intake, program and semester should I check?" if english
                else "Bạn muốn tra cho khóa, chương trình và học kỳ nào?"), []

    candidates, missing = _candidates(load_sources() if sources is None else sources, topic, audience, today or vietnam_today())
    if missing:
        labels = {"cohort": ("intake year", "khóa tuyển sinh"), "program": ("program", "chương trình đào tạo"),
                  "term": ("semester and academic year", "học kỳ và năm học")}
        details = ", ".join(labels[key][0 if english else 1] for key in ("cohort", "program", "term") if key in missing)
        return (f"Please specify the {details} so I can check the right UTH guidance." if english
                else f"Bạn cho mình biết {details} để đối chiếu đúng hướng dẫn UTH nhé."), []
    if not candidates:
        return ("I don't have a verified UTH source for this question and scope. Please check the university's official notices."
                if english else "Mình chưa có nguồn UTH đã kiểm tra cho câu hỏi và phạm vi này. Bạn xem thông báo chính thức của trường nhé."), []

    conflicts = _conflicting(candidates)
    if conflicts:
        references = [source.citation(item) for source, item in candidates if item.facet in conflicts][:4]
        return ("The available UTH sources give different instructions. Please confirm which applies with the issuing unit."
                if english else "Các nguồn UTH hiện có hướng dẫn khác nhau. Bạn cần đối chiếu với đơn vị ban hành trước khi áp dụng."), references

    selected = _select_passages(question, language, candidates)
    answer = "\n\n".join(getattr(item, language) for _, item in selected)
    return answer, [source.citation(item) for source, item in selected]
