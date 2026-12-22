"""Analyses: create, read, review, edit, answer and export."""

from typing import Annotated

from fastapi import APIRouter, Depends, Request
from fastapi.exceptions import RequestValidationError

from app.core.config import Settings, get_settings
from app.schemas.analysis import Analysis, AnswerResult, Brief
from app.schemas.requests import (
    ChangeProjectType,
    CreateAnalysis,
    EditItem,
    ErrorBody,
    FirewallRuleInfo,
    ProjectChecklist,
    RecordAnswer,
    ReviewItem,
    RuleDefinition,
    RulesCatalogueResponse,
    SampleBrief,
    SampleList,
)
from app.services.analyses import AnalysisService, WorkflowError
from app.services.decisions.catalogue import CATALOGUE
from app.services.llm.fixture import SAMPLES
from app.services.validation.rules import RULES


def _errors(*statuses: int) -> dict:
    return {status: {"model": ErrorBody} for status in statuses}


router = APIRouter(prefix="/api/v1", tags=["analyses"], responses=_errors(422))


def _service(request: Request) -> AnalysisService:
    return request.app.state.analyses


Service = Annotated[AnalysisService, Depends(_service)]


@router.post(
    "/analyses", summary="Analyse a client request", responses=_errors(413, 429, 500, 502, 503)
)
def create_analysis(
    body: CreateAnalysis, service: Service, settings: Annotated[Settings, Depends(get_settings)]
) -> Analysis:
    if len(body.brief) > settings.max_brief_chars:
        message = f"must be at most {settings.max_brief_chars} characters"
        raise RequestValidationError(
            [{"type": "string_too_long", "loc": ("body", "brief"), "msg": message}]
        )
    return service.create(body.brief, body.project_type)


@router.get("/analyses/{analysis_id}", summary="Read an analysis", responses=_errors(404))
def get_analysis(analysis_id: str, service: Service) -> Analysis:
    return service.get(analysis_id)


@router.patch("/analyses/{analysis_id}", summary="Correct the project type", responses=_errors(404))
def change_project_type(analysis_id: str, body: ChangeProjectType, service: Service) -> Analysis:
    return service.change_project_type(analysis_id, body.project_type)


@router.delete(
    "/analyses/{analysis_id}", status_code=204, summary="Delete it now", responses=_errors(404)
)
def delete_analysis(analysis_id: str, service: Service) -> None:
    service.delete(analysis_id)


@router.post(
    "/analyses/{analysis_id}/items/{item_id}/review",
    summary="Approve, reject or flag a requirement",
    responses=_errors(404, 409),
)
def review_item(analysis_id: str, item_id: str, body: ReviewItem, service: Service) -> Analysis:
    return service.review(analysis_id, item_id, body.review_status, body.revision, body.note)


@router.patch(
    "/analyses/{analysis_id}/items/{item_id}",
    summary="Change the wording of a requirement",
    responses=_errors(404, 409),
)
def edit_item(analysis_id: str, item_id: str, body: EditItem, service: Service) -> Analysis:
    return service.edit(analysis_id, item_id, body.revision, body.title, body.description)


@router.post(
    "/analyses/{analysis_id}/answers",
    summary="Record what the client answered",
    responses=_errors(404, 409),
)
def record_answer(analysis_id: str, body: RecordAnswer, service: Service) -> AnswerResult:
    return service.answer(
        analysis_id, body.answer, body.decision_id, body.contradiction_id, body.item_id
    )


@router.get(
    "/analyses/{analysis_id}/brief", summary="Export the safe brief", responses=_errors(404)
)
def get_brief(analysis_id: str, service: Service) -> Brief:
    return service.brief(analysis_id)


@router.get("/samples", summary="Sample requests for demos")
def list_samples() -> SampleList:
    return SampleList(
        samples=[
            SampleBrief(id=s.id, title=s.title, project_type=s.project_type, brief=s.brief)
            for s in SAMPLES
        ]
    )


def _to_checklist(project_type: str) -> ProjectChecklist:
    rules = CATALOGUE[project_type]
    return ProjectChecklist(
        project_type=project_type,
        rule_count=len(rules),
        rules=[
            RuleDefinition(
                id=rule.id,
                name=rule.name,
                priority=rule.priority,
                impacts=list(rule.impacts),
                explanation=rule.explanation,
                question=rule.question,
                resolution_condition=rule.resolution,
                trigger_text=rule.trigger_text,
                answer_kind=rule.answer,
                conflicts=list(rule.conflicts),
            )
            for rule in rules
        ],
    )


@router.get("/rules", summary="All project-type checklists and firewall rules")
def list_rules() -> RulesCatalogueResponse:
    return RulesCatalogueResponse(
        project_types=[_to_checklist(project_type) for project_type in CATALOGUE],
        firewall_rules=[
            FirewallRuleInfo(id=rule.id, name=rule.name, resolution=rule.resolution)
            for rule in RULES.values()
        ],
    )


@router.get(
    "/rules/{project_type}",
    summary="Checklist rules for one project type",
    responses=_errors(404),
)
def get_project_rules(project_type: str) -> ProjectChecklist:
    if project_type not in CATALOGUE:
        raise WorkflowError(
            404,
            "project_type_not_found",
            "Unknown project type. Choose website, branding, or web_app.",
        )
    return _to_checklist(project_type)
