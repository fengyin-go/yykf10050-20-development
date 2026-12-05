"""历史合同先例检索与引证接口：片段检索/证据、接替登记、引证签字与回查。

挂在 /api/history 下，必须先于通用资源路由注册，
否则 /api/history/precedents 会被 /api/{module}/{entry_id} 抢先匹配。
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.schemas import ActionResult
from app.services.history_precedent import PrecedentService

router = APIRouter(prefix="/api/history", tags=["历史合同先例"])
service = PrecedentService()


class FragmentPayload(BaseModel):
    values: dict[str, Any] = Field(default_factory=dict)


class SuccessorPayload(BaseModel):
    接替片段ID: int


class RevisePayload(BaseModel):
    changes: dict[str, Any] = Field(default_factory=dict)


class CitationPayload(BaseModel):
    片段ID: int
    有限接替授权: bool = False
    经办人: str = "经办人"


class SignPayload(BaseModel):
    复核人: str = "复核人"


class AuthorizePayload(BaseModel):
    授权: bool
    操作人: str = "经办人"


class ReselectPayload(BaseModel):
    片段ID: int
    有限接替授权: bool | None = None
    操作人: str = "经办人"


@router.get("/precedents", response_model=dict)
def search_precedents(
    风险依据: str = Query(default=""),
    合同编号: str = Query(default=""),
    合同标识: str = Query(default=""),
) -> dict[str, Any]:
    """按风险依据（含近义说法）检索可引用先例；普通损失说明等不列为可引用。"""
    return service.search_precedents(risk=风险依据, contract_no=合同编号, contract_key=合同标识)


@router.get("/contracts/{history_id}/fragments", response_model=dict)
def list_contract_fragments(history_id: int) -> dict[str, Any]:
    """打开某一历史合同的片段证据；同号合同按合同标识各自定位。"""
    result = service.list_contract_fragments(history_id)
    if result is None:
        raise HTTPException(status_code=404, detail=f"历史合同 {history_id} 不存在或已归档")
    return result


@router.get("/fragments/{fragment_id}", response_model=dict)
def get_fragment(fragment_id: int) -> dict[str, Any]:
    """片段证据详情：合同、片段、版本、适用条件与已登记接替。"""
    view = service.get_fragment(fragment_id)
    if view is None:
        raise HTTPException(status_code=404, detail=f"片段 {fragment_id} 不存在")
    return view


@router.post("/fragments", response_model=ActionResult)
def create_fragment(payload: FragmentPayload) -> ActionResult:
    view, message = service.create_fragment(payload.values)
    return ActionResult(ok=view is not None, message=message, entry=view)


@router.post("/fragments/{fragment_id}/revoke", response_model=ActionResult)
def revoke_fragment(fragment_id: int) -> ActionResult:
    view, message = service.revoke_fragment(fragment_id)
    return ActionResult(ok=view is not None, message=message, entry=view)


@router.post("/fragments/{fragment_id}/successor", response_model=ActionResult)
def register_successor(fragment_id: int, payload: SuccessorPayload) -> ActionResult:
    view, message = service.register_successor(fragment_id, payload.接替片段ID)
    return ActionResult(ok=view is not None, message=message, entry=view)


@router.post("/fragments/{fragment_id}/revise", response_model=ActionResult)
def revise_fragment(fragment_id: int, payload: RevisePayload) -> ActionResult:
    view, message = service.revise_fragment(fragment_id, payload.changes)
    return ActionResult(ok=view is not None, message=message, entry=view)


@router.post("/citations", response_model=ActionResult)
def create_citation(payload: CitationPayload) -> ActionResult:
    """经办人选中先例并（可选）授权有限接替，交人工复核。"""
    view, message = service.create_citation(payload.片段ID, payload.有限接替授权, payload.经办人)
    return ActionResult(ok=view is not None, message=message, entry=view)


@router.get("/citations", response_model=dict)
def list_citations() -> dict[str, Any]:
    return service.list_citations()


@router.get("/citations/{citation_id}", response_model=dict)
def get_citation(citation_id: int) -> dict[str, Any]:
    view = service.get_citation(citation_id)
    if view is None:
        raise HTTPException(status_code=404, detail=f"引证请求 {citation_id} 不存在")
    return view


@router.post("/citations/{citation_id}/sign", response_model=ActionResult)
def sign_citation(citation_id: int, payload: SignPayload) -> ActionResult:
    """人工复核签字：签发时核验实际引用片段资格；失败须重选、可接着办理。"""
    view, message, ok = service.sign_citation(citation_id, payload.复核人)
    return ActionResult(ok=ok, message=message, entry=view)


@router.post("/citations/{citation_id}/authorize", response_model=ActionResult)
def authorize_citation(citation_id: int, payload: AuthorizePayload) -> ActionResult:
    view, message = service.set_authorization(citation_id, payload.授权, payload.操作人)
    return ActionResult(ok=view is not None, message=message, entry=view)


@router.post("/citations/{citation_id}/reselect", response_model=ActionResult)
def reselect_citation(citation_id: int, payload: ReselectPayload) -> ActionResult:
    view, message = service.reselect_citation(
        citation_id, payload.片段ID, payload.有限接替授权, payload.操作人
    )
    return ActionResult(ok=view is not None, message=message, entry=view)


@router.get("/citations/{citation_id}/evidence", response_model=dict)
def citation_evidence(citation_id: int) -> dict[str, Any]:
    """回查引证：已签意见按签字时快照展示，原案现时状态不改写签字依据。"""
    view = service.citation_evidence(citation_id)
    if view is None:
        raise HTTPException(status_code=404, detail=f"引证请求 {citation_id} 不存在")
    return view
