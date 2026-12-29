"""Bộ luyện riêng: nhập file .json gồm khóa đọc (Course) và bộ hỏi đáp (PracticeSet), luyện trả lời và chấm điểm.

Nội dung nằm trong CSDL của người nhập, không nằm trong mã nguồn (repo công khai)."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlmodel import Session, select

from ..db import get_session
from ..models import Attempt, Course, PracticeSet
from ..services import llm, prompts
from .study import _profile_level

router = APIRouter(prefix="/api/practice", tags=["practice"])


# ---------- định dạng file nhập ----------
class SectionIn(BaseModel):
    heading: str
    paragraphs: list[str] = Field(min_length=1)


class TermIn(BaseModel):
    term: str
    vi: str = ""
    definition: str = ""


class ContentIn(BaseModel):
    sections: list[SectionIn] = Field(min_length=1)
    glossary: list[TermIn] = []
    takeaways_vi: list[str] = []


class ChoiceIn(BaseModel):
    type: str = ""
    question: str
    options: list[str] = Field(min_length=2)
    answer: str
    explanation_vi: str = ""


class OpenQIn(BaseModel):
    question: str
    model_answer: str = ""


class QuizIn(BaseModel):
    questions: list[ChoiceIn] = Field(min_length=1)
    open: Optional[OpenQIn] = None


class LessonIn(BaseModel):
    title: str
    focus: str = ""
    key_points: list[str] = []
    content: ContentIn
    quiz: Optional[QuizIn] = None


class CoursePack(BaseModel):
    topic: str
    title: str
    level: Literal["B1", "B2", "C1"] = "B2"
    goal: str = "overview"
    summary_vi: str = ""
    lessons: list[LessonIn] = Field(min_length=1, max_length=30)


class ItemIn(BaseModel):
    question: str
    answer: str
    points: list[str] = []
    followup: str = ""


class GroupIn(BaseModel):
    name: str
    items: list[ItemIn] = Field(min_length=1, max_length=100)


class QAPack(BaseModel):
    groups: list[GroupIn] = Field(min_length=1, max_length=30)


class PackIn(BaseModel):
    format: Literal["engagent-practice"]
    title: str = Field(min_length=1, max_length=200)
    course: Optional[CoursePack] = None
    qa: Optional[QAPack] = None


@router.post("/import")
def import_pack(body: PackIn, session: Session = Depends(get_session)):
    """Nhập bộ luyện. Nhập lại bộ cùng tên thì cập nhật nội dung, giữ tiến độ của các bài cùng tiêu đề."""
    if not body.course and not body.qa:
        raise HTTPException(400, "File không có bài đọc hay câu hỏi nào")
    out: dict = {"title": body.title, "lessons": 0, "questions": 0}
    if body.course:
        p = body.course
        for les in p.lessons:
            for q in les.quiz.questions if les.quiz else []:
                if q.answer not in q.options:
                    raise HTTPException(400, f"Đáp án không nằm trong các lựa chọn: {q.question}")
        c = session.exec(select(Course).where(Course.title == p.title, Course.topic == p.topic)).first() or Course(topic=p.topic)
        old = {x["title"]: x for x in c.lessons or []}
        c.title, c.level, c.goal, c.summary_vi = p.title, p.level, p.goal, p.summary_vi
        c.lessons = [{**les.model_dump(), "listening": None, "done": old.get(les.title, {}).get("done", False),
                      "score": old.get(les.title, {}).get("score")} for les in p.lessons]
        session.add(c)
        out["lessons"] = len(p.lessons)
    if body.qa:
        s = session.exec(select(PracticeSet).where(PracticeSet.title == body.title)).first() or PracticeSet(title=body.title)
        s.groups = [g.model_dump() for g in body.qa.groups]
        session.add(s)
        out["questions"] = sum(len(g.items) for g in body.qa.groups)
    session.commit()
    return out


def _get(session: Session, sid: int) -> PracticeSet:
    s = session.exec(select(PracticeSet).where(PracticeSet.id == sid)).first()
    if not s:
        raise HTTPException(404, "Không có bộ câu hỏi này")
    return s


@router.get("/sets")
def list_sets(session: Session = Depends(get_session)):
    """Mọi bộ câu hỏi của người đang đăng nhập, kèm điểm gần nhất của từng câu."""
    last = {a.task: a.score for a in session.exec(select(Attempt).where(Attempt.skill == "practice").order_by(Attempt.created_at)).all()}
    return [{"id": s.id, "title": s.title,
             "groups": [{"name": g["name"], "items": [{**it, "last_score": last.get(f"{s.id}:{it['question']}")} for it in g["items"]]}
                        for g in s.groups]}
            for s in session.exec(select(PracticeSet).order_by(PracticeSet.created_at.desc())).all()]


@router.delete("/sets/{sid}")
def delete_set(sid: int, session: Session = Depends(get_session)):
    session.delete(_get(session, sid))
    session.commit()
    return {"ok": True}


class AnswerIn(BaseModel):
    question: str
    answer: str


@router.post("/sets/{sid}/grade")
def grade(sid: int, body: AnswerIn, session: Session = Depends(get_session)):
    s = _get(session, sid)
    item = next((it for g in s.groups for it in g["items"] if it["question"] == body.question), None)
    if not item:
        raise HTTPException(404, "Không có câu hỏi này")
    if len(body.answer.split()) < 5:
        raise HTTPException(400, "Hãy trả lời ít nhất một câu hoàn chỉnh")
    try:
        r = llm.complete_json(
            prompts.PRACTICE_GRADE.format(level=_profile_level(session), question=item["question"], points="; ".join(item["points"]),
                                          model=item["answer"], answer=body.answer[:4000]),
            mock=lambda: {"content_score": 6, "language_band": 6.0, "feedback_vi": "[mock] Nhận xét thật cần key LLM.",
                          "corrected": body.answer, "missing_vi": [], "followup": item["followup"], "mock": True},
            max_tokens=2500, effort="low",
        )
    except llm.LLMError as e:
        raise HTTPException(502, str(e)) from e
    if not isinstance(r, dict) or not isinstance(r.get("content_score"), (int, float)):
        raise HTTPException(502, "AI chấm chưa đúng định dạng, hãy thử lại.")
    r["followup"] = r.get("followup") or item["followup"]
    if not r.get("mock"):
        session.add(Attempt(skill="practice", task=f"{s.id}:{item['question']}", input_text=body.answer, result=r, score=r["content_score"]))
        session.commit()
    return r
