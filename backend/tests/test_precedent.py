# 历史合同先例检索与引证办理测试：
# 检索排除、同号合同定位、有限接替签字、重选、已签意见回查。
import pytest

from app.services.history_precedent import PrecedentService

svc = PrecedentService()

# 种子片段：1=旧例(可引用) 2=同名不适用 3=普通损失说明 4=可接替新版v2.0
SEED_OLD = 1
SEED_SAME_NAME = 2
SEED_ORDINARY_LOSS = 3
SEED_NEW_VERSION = 4


def make_fragment(**overrides):
    """登记一条可引用的故意违约赔偿片段，返回片段视图。"""
    values = dict(
        合同标识=1,
        片段编号="PREV-T-001",
        版本="v1.0",
        案例名称="测试故意违约赔偿案",
        风险依据="故意违约赔偿",
        责任主体="供货方",
        触发条件="故意违约致使合同目的落空",
        结论="违约方按合同总额30%支付赔偿金",
        片段原文="测试原文：故意违约致使合同目的落空的，按合同总额30%赔偿。",
        可引用=True,
    )
    values.update(overrides)
    view, message = svc.create_fragment(values)
    assert view is not None, message
    return view


class TestPrecedentSearch:
    def test_near_synonym_search_excludes_ordinary_loss(self):
        """故意违约赔偿近义查询：普通损失条目不列为可引用，同名不适用案子同排除。"""
        result = svc.search_precedents(risk="故意违约")
        codes = {item["片段编号"] for item in result["items"]}
        assert "PREV-WY-001" in codes
        assert "PREV-WY-003" in codes
        assert "PREV-LS-001" not in codes  # 普通损失说明不可引用
        assert "PREV-WY-002" not in codes  # 同名但不适用

    def test_loose_query_lists_ordinary_loss_only_as_excluded(self):
        """宽泛查询命中普通损失条目时，只出现在不可引用清单并给出原因。"""
        result = svc.search_precedents(risk="违约")
        codes = {item["片段编号"] for item in result["items"]}
        excluded = {item["片段编号"]: item["原因"] for item in result["excluded"]}
        assert "PREV-LS-001" not in codes
        assert "PREV-LS-001" in excluded
        assert "普通损失" in excluded["PREV-LS-001"]
        assert "PREV-WY-002" in excluded

    def test_search_locates_contract_fragment_version(self):
        """检索结果必须能定位合同、片段及版本。"""
        result = svc.search_precedents(risk="故意违约赔偿")
        for item in result["items"]:
            assert item["合同标识"]
            assert item["合同编号"]
            assert item["片段编号"]
            assert item["版本"]


class TestContractFragments:
    def test_same_number_contracts_open_own_evidence(self):
        """两个同号合同（HIST-9001）按合同标识各自打开片段证据。"""
        first = svc.list_contract_fragments(4)
        second = svc.list_contract_fragments(5)
        assert first is not None and second is not None
        assert first["合同编号"] == second["合同编号"] == "HIST-9001"
        first_codes = {item["片段编号"] for item in first["items"]}
        second_codes = {item["片段编号"] for item in second["items"]}
        assert first_codes == {"PREV-WY-002"}
        assert second_codes == {"PREV-LS-001"}
        assert first_codes.isdisjoint(second_codes)

    def test_unknown_contract_returns_none(self):
        assert svc.list_contract_fragments(99999) is None


class TestCitationCreation:
    def test_ordinary_loss_not_citable(self):
        view, message = svc.create_citation(SEED_ORDINARY_LOSS, False, "经办人甲")
        assert view is None
        assert "不得作为引证" in message

    def test_same_name_inapplicable_not_citable(self):
        view, message = svc.create_citation(SEED_SAME_NAME, False, "经办人甲")
        assert view is None
        assert "不得作为引证" in message

    def test_create_with_authorization_keeps_choice(self):
        fragment = make_fragment(片段编号="PREV-T-CREATE")
        view, message = svc.create_citation(fragment["片段ID"], True, "经办人甲")
        assert view is not None, message
        assert view["status"] == "待签字"
        assert view["有限接替授权"] is True
        assert view["原片段编号"] == "PREV-T-CREATE"
        assert view["合同标识"] == fragment["合同标识"]
        assert view["原版本"] == "v1.0"


class TestSuccessionSign:
    def _prepare(self, authorize=True):
        """造一对旧例/新版，建引证、撤销旧例、登记唯一接替。"""
        old = make_fragment(片段编号="PREV-T-OLD")
        new = make_fragment(片段编号="PREV-T-NEW", 版本="v2.0", 合同标识=2)
        citation, message = svc.create_citation(old["片段ID"], authorize, "经办人甲")
        assert citation is not None, message
        view, message = svc.revoke_fragment(old["片段ID"])
        assert view is not None, message
        view, message = svc.register_successor(old["片段ID"], new["片段ID"])
        assert view is not None, message
        return old, new, citation

    def test_authorized_succession_cites_new_version(self):
        """旧例失效+本次授权+唯一接替+条件一致：直接引用新版并显示替换依据。"""
        old, new, citation = self._prepare()
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人乙")
        assert ok, message
        assert view["status"] == "已签字"
        assert view["实际引用片段ID"] == new["片段ID"]
        assert view["实际引用片段编号"] == "PREV-T-NEW"
        assert view["实际引用版本"] == "v2.0"
        assert "PREV-T-OLD" in view["替换依据"]
        assert "接替" in view["替换依据"]
        assert view["签字人"] == "复核人乙"

    def test_changed_subject_requires_reselect(self):
        """新版主体被改成另一责任方：签发时必须重选，不得自动改引。"""
        old, new, citation = self._prepare()
        view, message = svc.revise_fragment(new["片段ID"], {"责任主体": "采购方"})
        assert view is not None, message
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人乙")
        assert not ok
        assert view["status"] == "签字失败"
        assert "重选" in view["待确认事项"]
        # 签字失败可接着办理：重选新版（按修订后条件直接选用）后签字成功
        view, message = svc.reselect_citation(
            citation["引证ID"], new["片段ID"], None, "经办人甲"
        )
        assert view is not None, message
        assert view["status"] == "待签字"
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人乙")
        assert ok, message
        assert view["实际引用片段编号"] == "PREV-T-NEW"

    def test_revoked_authorization_requires_reselect(self):
        """撤掉本次接替授权后再提交原请求：必须重选。"""
        old, new, citation = self._prepare()
        view, message = svc.set_authorization(citation["引证ID"], False, "经办人甲")
        assert view is not None, message
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人乙")
        assert not ok
        assert view["status"] == "签字失败"
        assert "授权" in view["待确认事项"]
        assert "重选" in view["待确认事项"]

    def test_same_name_not_auto_cited(self):
        """同名同风险但无接替关系的案子不会被自动改引。"""
        old = make_fragment(片段编号="PREV-T-SAMEOLD", 案例名称="同名赔偿案")
        make_fragment(片段编号="PREV-T-SAMENAME", 案例名称="同名赔偿案", 合同标识=4)
        citation, message = svc.create_citation(old["片段ID"], True, "经办人甲")
        assert citation is not None, message
        svc.revoke_fragment(old["片段ID"])
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人乙")
        assert not ok
        assert view["status"] == "签字失败"
        assert view["实际引用片段ID"] is None
        assert "重选" in view["待确认事项"]

    def test_unique_successor_registration(self):
        """接替关系已登记唯一，不得重复登记。"""
        old = make_fragment(片段编号="PREV-T-UNIQ")
        first = make_fragment(片段编号="PREV-T-UNIQ1", 版本="v2.0")
        second = make_fragment(片段编号="PREV-T-UNIQ2", 版本="v3.0")
        view, message = svc.register_successor(old["片段ID"], first["片段ID"])
        assert view is not None, message
        view, message = svc.register_successor(old["片段ID"], second["片段ID"])
        assert view is None
        assert "唯一" in message

    def test_no_authorization_requires_reselect(self):
        """旧例失效且未授权接替：签字失败须重选。"""
        old = make_fragment(片段编号="PREV-T-NOAUTH")
        citation, _ = svc.create_citation(old["片段ID"], False, "经办人甲")
        svc.revoke_fragment(old["片段ID"])
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人乙")
        assert not ok
        assert view["status"] == "签字失败"
        assert "重选" in view["待确认事项"]

    def test_review_view_keeps_choice_authorization_qualification(self):
        """旧例失效时复核视图保留原选择、有限接替授权和接替片段当前资格。"""
        old, new, citation = self._prepare()
        view = svc.get_citation(citation["引证ID"])
        review = view["复核视图"]
        assert review["原选择"]["片段编号"] == "PREV-T-OLD"
        assert review["原选择"]["当前状态"] == "已撤销"
        assert review["有限接替授权"] is True
        qualification = review["接替片段当前资格"]
        assert qualification["片段编号"] == "PREV-T-NEW"
        assert qualification["条件一致"] is True
        assert qualification["可用"] is True


class TestSignedEvidence:
    def test_signed_opinion_not_rewritten(self):
        """已签意见仍指原案；旧例撤销、新版登记后签字依据不被覆盖。"""
        old = make_fragment(片段编号="PREV-T-HIST")
        citation, _ = svc.create_citation(old["片段ID"], True, "经办人甲")
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人乙")
        assert ok, message
        assert view["实际引用片段编号"] == "PREV-T-HIST"
        # 旧例随后撤销并登记唯一接替
        new = make_fragment(片段编号="PREV-T-HISTNEW", 版本="v2.0")
        svc.revoke_fragment(old["片段ID"])
        svc.register_successor(old["片段ID"], new["片段ID"])
        # 回查：原文仍指旧案，快照不改写，现时状态分列
        evidence = svc.citation_evidence(citation["引证ID"])
        assert evidence["status"] == "已签字"
        assert evidence["实际引用片段编号"] == "PREV-T-HIST"
        assert evidence["实际引用版本"] == "v1.0"
        assert evidence["签字依据快照"]["片段编号"] == "PREV-T-HIST"
        assert evidence["签字依据快照"]["版本"] == "v1.0"
        assert evidence["原案现时状态"] == "已撤销"
        # 已签字意见不得再签字改写
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人丙")
        assert not ok
        assert "不得改写" in message

    def test_seed_old_precedent_full_flow(self):
        """种子数据全流程：选旧例→授权→撤销→登记新版接替→签字引新版→回查。"""
        citation, message = svc.create_citation(SEED_OLD, True, "经办人甲")
        assert citation is not None, message
        svc.revoke_fragment(SEED_OLD)
        view, message = svc.register_successor(SEED_OLD, SEED_NEW_VERSION)
        assert view is not None, message
        view, message, ok = svc.sign_citation(citation["引证ID"], "复核人乙")
        assert ok, message
        assert view["实际引用片段编号"] == "PREV-WY-003"
        assert view["实际引用版本"] == "v2.0"
        evidence = svc.citation_evidence(citation["引证ID"])
        assert evidence["签字依据快照"]["片段编号"] == "PREV-WY-003"
        assert evidence["原案现时状态"] == "已撤销"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
