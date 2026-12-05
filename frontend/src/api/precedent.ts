/** 历史合同先例检索与引证办理的接口封装。 */
import { fetchJson, request } from './client'

export type FragmentView = {
  片段ID: number
  合同标识: number
  合同编号: string
  片段编号: string
  版本: string
  案例名称: string
  风险依据: string
  责任主体: string
  触发条件: string
  结论: string
  片段原文: string
  可引用: boolean
  不可引用原因: string
  状态: string
  接替片段ID: number | null
  接替登记时间: string | null
  修订轨迹: { 时间: string; 变更: string }[]
  接替片段?: {
    片段ID: number
    片段编号: string
    版本: string
    状态: string
    条件一致: boolean
  } | null
}

export type ExcludedView = {
  片段ID: number
  合同标识: number
  合同编号: string
  片段编号: string
  版本: string
  案例名称: string
  风险依据: string
  原因: string
}

export type SearchResult = {
  items: FragmentView[]
  excluded: ExcludedView[]
  total: number
}

export type ContractFragments = {
  合同标识: number
  合同编号: string
  合同摘要: string
  items: FragmentView[]
}

export type ReviewView = {
  原选择: {
    片段ID: number
    片段编号: string
    版本: string
    案例名称: string
    当前状态: string
  }
  有限接替授权: boolean
  接替片段当前资格: {
    片段ID: number
    片段编号?: string
    版本?: string
    当前状态: string
    条件一致?: boolean
    可用: boolean
  } | null
}

export type CitationView = {
  引证ID: number
  引证编号: string
  经办人: string
  合同标识: number
  合同编号: string
  原片段ID: number
  原片段编号: string
  原版本: string
  原案例名称: string
  原风险依据: string
  有限接替授权: boolean
  status: string
  实际引用片段ID: number | null
  实际引用片段编号: string | null
  实际引用版本: string | null
  替换依据: string | null
  待确认事项: string | null
  签字人: string | null
  签字时间: string | null
  复核视图: ReviewView
  轨迹: { 时间: string; 事件: string; 说明: string }[]
}

export type EvidenceView = CitationView & {
  签字依据快照: (Record<string, string | number> & { 片段编号?: string; 版本?: string }) | null
  原案现时状态: string
  回查说明: string
}

export type PrecedentActionResult = {
  ok: boolean
  message: string
  entry?: CitationView | FragmentView | null
}

async function post(path: string, body: unknown): Promise<PrecedentActionResult> {
  const response = await request(path, {
    method: 'POST',
    body: JSON.stringify(body),
  })
  return (await response.json()) as PrecedentActionResult
}

export function searchPrecedents(risk: string): Promise<SearchResult> {
  const query = new URLSearchParams({ 风险依据: risk })
  return fetchJson(`/api/history/precedents?${query}`)
}

export function listContractFragments(historyId: string): Promise<ContractFragments> {
  return fetchJson(`/api/history/contracts/${encodeURIComponent(historyId)}/fragments`)
}

export function listCitations(): Promise<{ items: CitationView[]; total: number }> {
  return fetchJson('/api/history/citations')
}

export function citationEvidence(citationId: number): Promise<EvidenceView> {
  return fetchJson(`/api/history/citations/${citationId}/evidence`)
}

export function createCitation(
  fragmentId: number,
  authorize: boolean,
  handler: string,
): Promise<PrecedentActionResult> {
  return post('/api/history/citations', {
    片段ID: fragmentId,
    有限接替授权: authorize,
    经办人: handler,
  })
}

export function signCitation(citationId: number, signer: string): Promise<PrecedentActionResult> {
  return post(`/api/history/citations/${citationId}/sign`, { 复核人: signer })
}

export function authorizeCitation(
  citationId: number,
  authorize: boolean,
): Promise<PrecedentActionResult> {
  return post(`/api/history/citations/${citationId}/authorize`, {
    授权: authorize,
    操作人: '经办人',
  })
}

export function reselectCitation(
  citationId: number,
  fragmentId: number,
  authorize: boolean | null,
): Promise<PrecedentActionResult> {
  return post(`/api/history/citations/${citationId}/reselect`, {
    片段ID: fragmentId,
    有限接替授权: authorize,
    操作人: '经办人',
  })
}

export function revokeFragment(fragmentId: number): Promise<PrecedentActionResult> {
  return post(`/api/history/fragments/${fragmentId}/revoke`, {})
}

export function registerSuccessor(
  fragmentId: number,
  successorId: number,
): Promise<PrecedentActionResult> {
  return post(`/api/history/fragments/${fragmentId}/successor`, { 接替片段ID: successorId })
}

export function reviseFragment(
  fragmentId: number,
  changes: Record<string, string>,
): Promise<PrecedentActionResult> {
  return post(`/api/history/fragments/${fragmentId}/revise`, { changes })
}
