"""历史合同先例检索与引证办理。

经办人从原文片段中按风险依据检索可引用先例，选中后交人工复核签字；
旧例失效时，只有本次明确授权、已登记唯一接替且主体/触发条件/结论一致的
接替片段才能被引用，否则签字失败、必须重选。已签意见以签字时快照为准，
原案与接替片段的现时状态不回写历史签字依据。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.store import store

FRAGMENTS = "history_fragment"
CITATIONS = "history_citation"

# 风险依据近义词组：查询词命中组内任一说法，即按整组扩展匹配。
RISK_SYNONYM_GROUPS = [
    {"故意违约赔偿", "故意违约", "恶意违约", "恶意违约赔偿", "违约赔偿"},
    {"普通损失说明", "普通损失", "损失说明"},
]

# 接替资格对比字段：主体、触发条件、结论必须一致。
CONDITION_FIELDS = ["责任主体", "触发条件", "结论"]

FRAGMENT_REQUIRED = ["合同标识", "片段编号", "版本", "风险依据", "责任主体", "触发条件", "结论"]


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _expand_terms(query: str) -> set[str]:
    terms = {query}
    for group in RISK_SYNONYM_GROUPS:
        if any(item in query or query in item for item in group):
            terms |= group
    return terms


class PrecedentService:
    """历史合同先例片段与引证请求的领域规则。"""

    # ---------- 片段检索与证据 ----------
    def search_precedents(
        self,
        risk: str = "",
        contract_no: str = "",
        contract_key: str = "",
    ) -> dict[str, Any]:
        """按风险依据（含近义说法）检索片段；普通损失说明等不可引用条目不列为可引用。"""
        terms = _expand_terms(risk.strip()) if risk.strip() else set()
        matched: list[dict[str, Any]] = []
        for row in store.rows(FRAGMENTS):
            if contract_no.strip() and contract_no.strip() not in str(row.get("合同编号", "")):
                continue
            if contract_key.strip() and str(row.get("合同标识", "")) != contract_key.strip():
                continue
            if terms:
                haystack = "".join(
                    str(row.get(field, "")) for field in ("风险依据", "案例名称", "触发条件")
                )
                if not any(term in haystack for term in terms):
                    continue
            matched.append(row)
        items = [self._fragment_view(row) for row in matched if row.get("可引用")]
        excluded = [
            {
                "片段ID": row["id"],
                "合同标识": row["合同标识"],
                "合同编号": row["合同编号"],
                "片段编号": row["片段编号"],
                "版本": row["版本"],
                "案例名称": row["案例名称"],
                "风险依据": row["风险依据"],
                "原因": row.get("不可引用原因") or "该条目不属可引用先例",
            }
            for row in matched
            if not row.get("可引用")
        ]
        return {"items": items, "excluded": excluded, "total": len(items)}

    def list_contract_fragments(self, history_id: int) -> dict[str, Any] | None:
        """打开某一历史合同（按合同标识）的片段证据；同号合同各自独立。"""
        contract = store.find("history", history_id)
        if contract is None:
            return None
        items = [
            self._fragment_view(row)
            for row in store.rows(FRAGMENTS)
            if row.get("合同标识") == history_id
        ]
        return {
            "合同标识": history_id,
            "合同编号": contract.get("合同编号", ""),
            "合同摘要": contract.get("合同摘要", ""),
            "items": items,
        }

    def get_fragment(self, fragment_id: int) -> dict[str, Any] | None:
        row = store.find(FRAGMENTS, fragment_id)
        if row is None:
            return None
        view = self._fragment_view(row)
        successor_id = row.get("接替片段ID")
        view["接替片段"] = None
        if successor_id:
            successor = store.find(FRAGMENTS, successor_id)
            view["接替片段"] = (
                None
                if successor is None
                else {
                    "片段ID": successor["id"],
                    "片段编号": successor["片段编号"],
                    "版本": successor["版本"],
                    "状态": successor.get("status", "有效"),
                    "条件一致": self._same_conditions(row, successor),
                }
            )
        return view

    # ---------- 片段登记与维护 ----------
    def create_fragment(self, values: dict[str, Any]) -> tuple[dict[str, Any] | None, str]:
        missing = [f for f in FRAGMENT_REQUIRED if not str(values.get(f) or "").strip()]
        if missing:
            return None, f"缺少必填字段：{'、'.join(missing)}"
        try:
            contract_key = int(values["合同标识"])
        except (TypeError, ValueError):
            return None, "合同标识必须为历史合同ID"
        contract = store.find("history", contract_key)
        if contract is None:
            return None, f"历史合同 {contract_key} 不存在，无法登记片段"
        with store.edit(FRAGMENTS):
            rows = store.rows(FRAGMENTS)
            new_id = max((int(row.get("id", 0)) for row in rows), default=0) + 1
            citable = values.get("可引用", True)
            row = {
                "id": new_id,
                "status": "有效",
                "合同标识": contract_key,
                "合同编号": contract.get("合同编号", ""),
                "片段编号": str(values["片段编号"]).strip(),
                "版本": str(values["版本"]).strip(),
                "案例名称": str(values.get("案例名称") or "").strip(),
                "风险依据": str(values["风险依据"]).strip(),
                "责任主体": str(values["责任主体"]).strip(),
                "触发条件": str(values["触发条件"]).strip(),
                "结论": str(values["结论"]).strip(),
                "片段原文": str(values.get("片段原文") or "").strip(),
                "可引用": bool(citable),
                "不可引用原因": "" if citable else str(values.get("不可引用原因") or "该条目不属可引用先例"),
                "接替片段ID": None,
                "接替登记时间": None,
                "修订轨迹": [],
            }
            rows.append(row)
            return self._fragment_view(row), f"片段{row['片段编号']}已登记"

    def revoke_fragment(self, fragment_id: int) -> tuple[dict[str, Any] | None, str]:
        """撤销片段：旧例失效，此后引证只能走已登记接替或重选。"""
        with store.edit(FRAGMENTS):
            row = store.find(FRAGMENTS, fragment_id)
            if row is None:
                return None, f"片段 {fragment_id} 不存在"
            if row.get("status") != "有效":
                return None, f"片段{row['片段编号']}当前为{row.get('status')}，无需撤销"
            row["status"] = "已撤销"
            return self._fragment_view(row), f"片段{row['片段编号']}已撤销"

    def register_successor(
        self, fragment_id: int, successor_id: int
    ) -> tuple[dict[str, Any] | None, str]:
        """登记唯一接替关系；资格（主体/触发/结论一致且现行有效）在签发时核验。"""
        if fragment_id == successor_id:
            return None, "接替片段不能是片段自身"
        with store.edit(FRAGMENTS):
            row = store.find(FRAGMENTS, fragment_id)
            if row is None:
                return None, f"片段 {fragment_id} 不存在"
            successor = store.find(FRAGMENTS, successor_id)
            if successor is None:
                return None, f"接替片段 {successor_id} 不存在"
            if row.get("接替片段ID"):
                return None, f"片段{row['片段编号']}已登记唯一接替，不得重复登记"
            if not successor.get("可引用"):
                return None, f"片段{successor['片段编号']}不可引用，不能登记为接替"
            if successor.get("status") != "有效":
                return None, f"片段{successor['片段编号']}当前已失效，不能登记为接替"
            row["接替片段ID"] = successor_id
            row["接替登记时间"] = _now()
            view = self._fragment_view(row)
            view["接替片段"] = {
                "片段ID": successor["id"],
                "片段编号": successor["片段编号"],
                "版本": successor["版本"],
                "状态": successor.get("status", "有效"),
                "条件一致": self._same_conditions(row, successor),
            }
            return view, f"已登记{row['片段编号']}的唯一接替片段{successor['片段编号']}"

    def revise_fragment(
        self, fragment_id: int, changes: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, str]:
        """修订片段适用条件（主体/触发/结论），修订轨迹留痕。"""
        allowed = [f for f in CONDITION_FIELDS if str(changes.get(f) or "").strip()]
        if not allowed:
            return None, "没有可修订的适用条件字段（责任主体/触发条件/结论）"
        with store.edit(FRAGMENTS):
            row = store.find(FRAGMENTS, fragment_id)
            if row is None:
                return None, f"片段 {fragment_id} 不存在"
            if row.get("status") != "有效":
                return None, f"片段{row['片段编号']}已撤销，不得修订"
            log = []
            for field in allowed:
                old = str(row.get(field, ""))
                new = str(changes[field]).strip()
                if old != new:
                    log.append(f"{field}：{old}→{new}")
                    row[field] = new
            if not log:
                return None, "修订内容与现有适用条件一致，无需变更"
            row.setdefault("修订轨迹", []).append({"时间": _now(), "变更": "；".join(log)})
            return self._fragment_view(row), f"片段{row['片段编号']}适用条件已修订"

    # ---------- 引证请求 ----------
    def create_citation(
        self, fragment_id: int, authorize: bool, handler: str
    ) -> tuple[dict[str, Any] | None, str]:
        """经办人选中先例交人工复核；普通损失说明与同名不适用案子不得作为引证。"""
        fragment = store.find(FRAGMENTS, fragment_id)
        if fragment is None:
            return None, f"片段 {fragment_id} 不存在"
        if not fragment.get("可引用"):
            reason = fragment.get("不可引用原因") or "该条目不属可引用先例"
            return None, f"片段{fragment['片段编号']}（{fragment['风险依据']}）不得作为引证：{reason}"
        if fragment.get("status") != "有效":
            return None, f"片段{fragment['片段编号']}已失效，不能作为引证"
        handler = handler.strip() or "经办人"
        with store.edit(CITATIONS):
            rows = store.rows(CITATIONS)
            new_id = max((int(row.get("id", 0)) for row in rows), default=0) + 1
            request = {
                "id": new_id,
                "引证编号": f"CITE-{new_id:04d}",
                "经办人": handler,
                "合同标识": fragment["合同标识"],
                "合同编号": fragment["合同编号"],
                "原片段ID": fragment["id"],
                "原片段编号": fragment["片段编号"],
                "原版本": fragment["版本"],
                "原案例名称": fragment["案例名称"],
                "原风险依据": fragment["风险依据"],
                "有限接替授权": bool(authorize),
                "status": "待签字",
                "实际引用片段ID": None,
                "实际引用片段编号": None,
                "实际引用版本": None,
                "替换依据": None,
                "待确认事项": None,
                "签字人": None,
                "签字时间": None,
                "签字依据快照": None,
                "轨迹": [
                    {
                        "时间": _now(),
                        "事件": "创建引证",
                        "说明": f"经办人{handler}选中{fragment['片段编号']}（{fragment['版本']}）"
                        + ("，授权旧例失效时使用已登记唯一接替" if authorize else "，未授权接替"),
                    }
                ],
            }
            rows.append(request)
            return self._citation_view(request), f"引证请求{request['引证编号']}已登记，待人工复核签字"

    def list_citations(self) -> dict[str, Any]:
        items = [self._citation_view(row) for row in store.rows(CITATIONS)]
        return {"items": items, "total": len(items)}

    def get_citation(self, citation_id: int) -> dict[str, Any] | None:
        row = store.find(CITATIONS, citation_id)
        return None if row is None else self._citation_view(row)

    def sign_citation(
        self, citation_id: int, signer: str
    ) -> tuple[dict[str, Any] | None, str, bool]:
        """人工复核签字：核验原引证或有限接替，落签字快照；失败须重选、可接着办理。"""
        with store.edit(CITATIONS):
            request = store.find(CITATIONS, citation_id)
            if request is None:
                return None, f"引证请求 {citation_id} 不存在", False
            if request["status"] == "已签字":
                return None, f"引证请求{request['引证编号']}已签字，历史签字依据不得改写", False
            original = store.find(FRAGMENTS, request["原片段ID"])
            if original is None:
                return self._fail_sign(request, "原选片段已不存在，经办人须重选引证")
            if original.get("status") == "有效":
                actual, basis = original, None
            else:
                if not request["有限接替授权"]:
                    return self._fail_sign(
                        request, "旧例已失效，本次未授权有限接替，经办人须重选引证或补充授权"
                    )
                successor_id = original.get("接替片段ID")
                if not successor_id:
                    return self._fail_sign(
                        request, "旧例已失效且未登记唯一接替片段，经办人须重选引证"
                    )
                successor = store.find(FRAGMENTS, successor_id)
                if successor is None:
                    return self._fail_sign(request, "已登记的接替片段不存在，经办人须重选引证")
                if successor.get("status") != "有效":
                    return self._fail_sign(
                        request,
                        f"接替片段{successor['片段编号']}当前已失效，经办人须重选引证",
                    )
                if not self._same_conditions(original, successor):
                    return self._fail_sign(
                        request,
                        f"接替片段{successor['片段编号']}的主体、触发条件或结论与旧例不一致，"
                        "不得自动改引，经办人须重选引证",
                    )
                actual = successor
                basis = (
                    f"旧例{original['片段编号']}（{original['版本']}）已撤销，经本次明确授权，"
                    f"改用已登记唯一接替{successor['片段编号']}（{successor['版本']}），"
                    "主体、触发条件、结论一致"
                )
            request["status"] = "已签字"
            request["实际引用片段ID"] = actual["id"]
            request["实际引用片段编号"] = actual["片段编号"]
            request["实际引用版本"] = actual["版本"]
            request["替换依据"] = basis
            request["待确认事项"] = None
            request["签字人"] = signer.strip() or "复核人"
            request["签字时间"] = _now()
            request["签字依据快照"] = self._snapshot(actual)
            request["轨迹"].append(
                {
                    "时间": _now(),
                    "事件": "签字成功",
                    "说明": basis or f"原引证{actual['片段编号']}（{actual['版本']}）现行有效，直接引用",
                }
            )
            message = (
                f"引证{request['引证编号']}已签字，采用{actual['片段编号']}（{actual['版本']}）"
            )
            if basis:
                message += f"；替换依据：{basis}"
            return self._citation_view(request), message, True

    def set_authorization(
        self, citation_id: int, authorize: bool, operator: str
    ) -> tuple[dict[str, Any] | None, str]:
        """设置或撤销本次有限接替授权；已签字意见不得变更。"""
        with store.edit(CITATIONS):
            request = store.find(CITATIONS, citation_id)
            if request is None:
                return None, f"引证请求 {citation_id} 不存在"
            if request["status"] == "已签字":
                return None, f"引证请求{request['引证编号']}已签字，授权不得变更"
            request["有限接替授权"] = bool(authorize)
            request["轨迹"].append(
                {
                    "时间": _now(),
                    "事件": "授权变更",
                    "说明": f"{operator.strip() or '经办人'}"
                    + ("授权旧例失效时使用已登记唯一接替" if authorize else "撤销本次接替授权"),
                }
            )
            return self._citation_view(request), (
                "已授权有限接替" if authorize else "已撤销本次接替授权"
            )

    def reselect_citation(
        self,
        citation_id: int,
        fragment_id: int,
        authorize: bool | None,
        operator: str,
    ) -> tuple[dict[str, Any] | None, str]:
        """签字失败或待签字时重选引证；保留轨迹，重选后回到待签字。"""
        fragment = store.find(FRAGMENTS, fragment_id)
        if fragment is None:
            return None, f"片段 {fragment_id} 不存在"
        if not fragment.get("可引用"):
            reason = fragment.get("不可引用原因") or "该条目不属可引用先例"
            return None, f"片段{fragment['片段编号']}（{fragment['风险依据']}）不得作为引证：{reason}"
        if fragment.get("status") != "有效":
            return None, f"片段{fragment['片段编号']}已失效，不能作为引证"
        with store.edit(CITATIONS):
            request = store.find(CITATIONS, citation_id)
            if request is None:
                return None, f"引证请求 {citation_id} 不存在"
            if request["status"] == "已签字":
                return None, f"引证请求{request['引证编号']}已签字，不得重选改写"
            old_code = request["原片段编号"]
            request["合同标识"] = fragment["合同标识"]
            request["合同编号"] = fragment["合同编号"]
            request["原片段ID"] = fragment["id"]
            request["原片段编号"] = fragment["片段编号"]
            request["原版本"] = fragment["版本"]
            request["原案例名称"] = fragment["案例名称"]
            request["原风险依据"] = fragment["风险依据"]
            if authorize is not None:
                request["有限接替授权"] = bool(authorize)
            request["status"] = "待签字"
            request["实际引用片段ID"] = None
            request["实际引用片段编号"] = None
            request["实际引用版本"] = None
            request["替换依据"] = None
            request["待确认事项"] = None
            request["签字人"] = None
            request["签字时间"] = None
            request["签字依据快照"] = None
            request["轨迹"].append(
                {
                    "时间": _now(),
                    "事件": "重选引证",
                    "说明": f"{operator.strip() or '经办人'}将引证由{old_code}重选为"
                    f"{fragment['片段编号']}（{fragment['版本']}）",
                }
            )
            return self._citation_view(request), (
                f"已重选引证为{fragment['片段编号']}（{fragment['版本']}），待人工复核签字"
            )

    def citation_evidence(self, citation_id: int) -> dict[str, Any] | None:
        """回查引证：已签意见以签字时快照为准，原案现时状态分列展示、不改写。"""
        request = store.find(CITATIONS, citation_id)
        if request is None:
            return None
        view = self._citation_view(request)
        original = store.find(FRAGMENTS, request["原片段ID"])
        view["签字依据快照"] = request.get("签字依据快照")
        view["原案现时状态"] = original.get("status", "不存在") if original else "不存在"
        view["回查说明"] = (
            "已签意见以签字时快照为准，原案现时状态与接替片段现时资格不改写签字依据"
            if request.get("签字依据快照")
            else "尚未签字，复核视图展示原选择、有限接替授权与接替片段当前资格"
        )
        return view

    # ---------- 内部 ----------
    def _fail_sign(
        self, request: dict[str, Any], reason: str
    ) -> tuple[dict[str, Any], str, bool]:
        """签字失败：保留原选择与授权，记录待确认事项，可接着办理原引证。"""
        request["status"] = "签字失败"
        request["待确认事项"] = reason
        request["轨迹"].append({"时间": _now(), "事件": "签字失败", "说明": reason})
        return self._citation_view(request), f"签字失败：{reason}", False

    def _same_conditions(self, a: dict[str, Any], b: dict[str, Any]) -> bool:
        return all(str(a.get(f, "")) == str(b.get(f, "")) for f in CONDITION_FIELDS)

    def _snapshot(self, fragment: dict[str, Any]) -> dict[str, Any]:
        return {
            "片段ID": fragment["id"],
            "合同标识": fragment["合同标识"],
            "合同编号": fragment["合同编号"],
            "片段编号": fragment["片段编号"],
            "版本": fragment["版本"],
            "案例名称": fragment["案例名称"],
            "风险依据": fragment["风险依据"],
            "责任主体": fragment["责任主体"],
            "触发条件": fragment["触发条件"],
            "结论": fragment["结论"],
            "片段原文": fragment.get("片段原文", ""),
            "快照时间": _now(),
        }

    def _fragment_view(self, row: dict[str, Any]) -> dict[str, Any]:
        return {
            "片段ID": row["id"],
            "合同标识": row["合同标识"],
            "合同编号": row["合同编号"],
            "片段编号": row["片段编号"],
            "版本": row["版本"],
            "案例名称": row["案例名称"],
            "风险依据": row["风险依据"],
            "责任主体": row["责任主体"],
            "触发条件": row["触发条件"],
            "结论": row["结论"],
            "片段原文": row.get("片段原文", ""),
            "可引用": bool(row.get("可引用")),
            "不可引用原因": row.get("不可引用原因", ""),
            "状态": row.get("status", "有效"),
            "接替片段ID": row.get("接替片段ID"),
            "接替登记时间": row.get("接替登记时间"),
            "修订轨迹": row.get("修订轨迹", []),
        }

    def _review_view(self, request: dict[str, Any]) -> dict[str, Any]:
        """复核视图：原选择、有限接替授权与接替片段当前资格。"""
        original = store.find(FRAGMENTS, request["原片段ID"])
        view: dict[str, Any] = {
            "原选择": {
                "片段ID": request["原片段ID"],
                "片段编号": request["原片段编号"],
                "版本": request["原版本"],
                "案例名称": request["原案例名称"],
                "当前状态": original.get("status", "不存在") if original else "不存在",
            },
            "有限接替授权": bool(request["有限接替授权"]),
            "接替片段当前资格": None,
        }
        successor_id = original.get("接替片段ID") if original else None
        if successor_id:
            successor = store.find(FRAGMENTS, successor_id)
            if successor is None:
                view["接替片段当前资格"] = {
                    "片段ID": successor_id,
                    "当前状态": "不存在",
                    "可用": False,
                }
            else:
                consistent = self._same_conditions(original, successor)
                view["接替片段当前资格"] = {
                    "片段ID": successor["id"],
                    "片段编号": successor["片段编号"],
                    "版本": successor["版本"],
                    "当前状态": successor.get("status", "有效"),
                    "条件一致": consistent,
                    "可用": consistent and successor.get("status") == "有效",
                }
        return view

    def _citation_view(self, request: dict[str, Any]) -> dict[str, Any]:
        return {
            "引证ID": request["id"],
            "引证编号": request["引证编号"],
            "经办人": request["经办人"],
            "合同标识": request["合同标识"],
            "合同编号": request["合同编号"],
            "原片段ID": request["原片段ID"],
            "原片段编号": request["原片段编号"],
            "原版本": request["原版本"],
            "原案例名称": request["原案例名称"],
            "原风险依据": request["原风险依据"],
            "有限接替授权": bool(request["有限接替授权"]),
            "status": request["status"],
            "实际引用片段ID": request["实际引用片段ID"],
            "实际引用片段编号": request["实际引用片段编号"],
            "实际引用版本": request["实际引用版本"],
            "替换依据": request["替换依据"],
            "待确认事项": request["待确认事项"],
            "签字人": request["签字人"],
            "签字时间": request["签字时间"],
            "复核视图": self._review_view(request),
            "轨迹": list(request["轨迹"]),
        }
