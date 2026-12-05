<template>
  <section class="precedent-panel" data-testid="precedent-panel">
    <h3>先例检索与引证办理</h3>
    <p class="panel-desc">
      按风险依据检索历史合同原文片段，选中可引用先例后交人工复核签字；旧例失效时，
      仅在本次明确授权、已登记唯一接替且主体/触发条件/结论一致时才可改用接替片段，
      普通损失说明与同名但不适用的案子不能作为引证。
    </p>

    <form class="filter-bar" @submit.prevent="runSearch">
      <label class="filter-item">
        <span>风险依据</span>
        <input
          v-model="riskQuery"
          data-testid="precedent-query"
          placeholder="按风险依据检索片段，如：故意违约赔偿"
        />
      </label>
      <button class="btn" data-testid="precedent-search" type="submit">检索先例</button>
    </form>

    <div v-if="searched" class="panel-block">
      <h4>可引用先例（{{ searchResult?.total ?? 0 }}）</h4>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>合同编号</th><th>合同标识</th><th>片段编号</th><th>版本</th>
              <th>案例名称</th><th>责任主体</th><th>触发条件</th><th>结论</th>
              <th>状态</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in searchResult?.items ?? []" :key="item.片段ID" :data-testid="`precedent-${item.片段ID}`">
              <td>{{ item.合同编号 }}</td>
              <td>{{ item.合同标识 }}</td>
              <td>{{ item.片段编号 }}</td>
              <td>{{ item.版本 }}</td>
              <td>{{ item.案例名称 }}</td>
              <td>{{ item.责任主体 }}</td>
              <td>{{ item.触发条件 }}</td>
              <td>{{ item.结论 }}</td>
              <td>{{ item.状态 }}</td>
              <td>
                <button
                  class="link"
                  type="button"
                  :data-testid="`cite-${item.片段ID}`"
                  @click="openCite(item)"
                >
                  选中引证
                </button>
              </td>
            </tr>
            <tr v-if="!searchResult?.items?.length">
              <td colspan="10" class="empty-state">没有可引用先例</td>
            </tr>
          </tbody>
        </table>
      </div>
      <p
        v-for="ex in searchResult?.excluded ?? []"
        :key="ex.片段ID"
        class="excluded-line"
        :data-testid="`excluded-${ex.片段ID}`"
      >
        不可引用：{{ ex.片段编号 }}（{{ ex.版本 }}，{{ ex.案例名称 }}，合同{{ ex.合同编号 }}/标识{{ ex.合同标识 }}）— {{ ex.原因 }}
      </p>
    </div>

    <div class="panel-block">
      <h4>合同片段证据</h4>
      <form class="filter-bar" @submit.prevent="openContract">
        <label class="filter-item">
          <span>合同标识</span>
          <input
            v-model="contractKey"
            data-testid="contract-key"
            placeholder="历史合同ID，同号合同各自定位"
          />
        </label>
        <button class="btn" data-testid="open-fragments" type="submit">打开片段证据</button>
      </form>
      <div v-if="contractEvidence">
        <p class="panel-desc">
          合同 {{ contractEvidence.合同编号 }}（标识 {{ contractEvidence.合同标识 }}）：{{ contractEvidence.合同摘要 }}
        </p>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr>
                <th>片段编号</th><th>版本</th><th>风险依据</th><th>责任主体</th>
                <th>触发条件</th><th>结论</th><th>可引用</th><th>状态</th>
                <th>已登记接替</th><th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="frag in contractEvidence.items" :key="frag.片段ID" :data-testid="`fragment-${frag.片段ID}`">
                <td>{{ frag.片段编号 }}</td>
                <td>{{ frag.版本 }}</td>
                <td>{{ frag.风险依据 }}</td>
                <td>{{ frag.责任主体 }}</td>
                <td>{{ frag.触发条件 }}</td>
                <td>{{ frag.结论 }}</td>
                <td>{{ frag.可引用 ? '是' : `否（${frag.不可引用原因}）` }}</td>
                <td>{{ frag.状态 }}</td>
                <td>{{ frag.接替片段ID ? `片段#${frag.接替片段ID}` : '—' }}</td>
                <td class="row-actions">
                  <button class="link" type="button" @click="revoke(frag)">撤销片段</button>
                  <button class="link" type="button" @click="register(frag)">登记接替</button>
                  <button class="link" type="button" @click="revise(frag)">修订条件</button>
                </td>
              </tr>
              <tr v-if="!contractEvidence.items.length">
                <td colspan="10" class="empty-state">该合同暂无原文片段</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </div>

    <div class="panel-block">
      <h4>引证请求（人工复核办理）</h4>
      <div class="table-scroll">
        <table class="data-table">
          <thead>
            <tr>
              <th>引证编号</th><th>原选择</th><th>有限接替授权</th><th>接替片段当前资格</th>
              <th>状态</th><th>本次采用</th><th>替换依据 / 待确认事项</th><th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="cite in citations" :key="cite.引证ID" :data-testid="`citation-${cite.引证ID}`">
              <td>{{ cite.引证编号 }}</td>
              <td>
                {{ cite.原片段编号 }}（{{ cite.原版本 }}）
                <span class="muted">现状：{{ cite.复核视图.原选择.当前状态 }}</span>
              </td>
              <td>{{ cite.有限接替授权 ? '已授权' : '未授权' }}</td>
              <td>
                <template v-if="cite.复核视图.接替片段当前资格">
                  {{ cite.复核视图.接替片段当前资格.片段编号 ?? `#${cite.复核视图.接替片段当前资格.片段ID}` }}
                  <span class="muted">
                    {{ cite.复核视图.接替片段当前资格.当前状态 }} /
                    {{ cite.复核视图.接替片段当前资格.可用 ? '可用' : '不可用' }}
                  </span>
                </template>
                <template v-else>—</template>
              </td>
              <td>{{ cite.status }}</td>
              <td>
                <template v-if="cite.实际引用片段编号">
                  {{ cite.实际引用片段编号 }}（{{ cite.实际引用版本 }}）
                </template>
                <template v-else>—</template>
              </td>
              <td>
                <span v-if="cite.替换依据">{{ cite.替换依据 }}</span>
                <span v-else-if="cite.待确认事项" class="error-text">{{ cite.待确认事项 }}</span>
                <span v-else>—</span>
              </td>
              <td class="row-actions">
                <button
                  v-if="cite.status !== '已签字'"
                  class="link"
                  type="button"
                  :data-testid="`sign-${cite.引证ID}`"
                  @click="sign(cite)"
                >
                  签字
                </button>
                <button
                  v-if="cite.status !== '已签字'"
                  class="link"
                  type="button"
                  @click="toggleAuthorize(cite)"
                >
                  {{ cite.有限接替授权 ? '撤销授权' : '授权接替' }}
                </button>
                <button
                  v-if="cite.status !== '已签字'"
                  class="link"
                  type="button"
                  @click="reselect(cite)"
                >
                  重选引证
                </button>
                <button
                  class="link"
                  type="button"
                  :data-testid="`evidence-${cite.引证ID}`"
                  @click="openEvidence(cite)"
                >
                  回查
                </button>
              </td>
            </tr>
            <tr v-if="!citations.length">
              <td colspan="8" class="empty-state">暂无引证请求，可先从先例检索中选中引证</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <div v-if="evidence" class="panel-block evidence-block" data-testid="evidence-panel">
      <h4>回查引证 {{ evidence.引证编号 }}</h4>
      <p class="panel-desc">{{ evidence.回查说明 }}</p>
      <dl class="evidence-grid">
        <dt>状态</dt><dd>{{ evidence.status }}</dd>
        <dt>签字人 / 时间</dt><dd>{{ evidence.签字人 ?? '—' }} / {{ evidence.签字时间 ?? '—' }}</dd>
        <dt>原案现时状态</dt><dd>{{ evidence.原案现时状态 }}</dd>
        <template v-if="evidence.签字依据快照">
          <dt>签字依据快照</dt>
          <dd>
            {{ evidence.签字依据快照.片段编号 }}（{{ evidence.签字依据快照.版本 }}）·
            {{ evidence.签字依据快照.责任主体 }} · {{ evidence.签字依据快照.触发条件 }} ·
            {{ evidence.签字依据快照.结论 }}
          </dd>
          <dt>快照原文</dt>
          <dd>{{ evidence.签字依据快照.片段原文 }}</dd>
        </template>
        <dt>办理轨迹</dt>
        <dd>
          <p v-for="(log, index) in evidence.轨迹" :key="index" class="trace-line">
            {{ log.时间 }} · {{ log.事件 }} · {{ log.说明 }}
          </p>
        </dd>
      </dl>
      <button class="btn ghost" type="button" @click="evidence = null">收起</button>
    </div>

    <div v-if="citeTarget" class="modal-backdrop" data-testid="cite-modal">
      <form class="modal" @submit.prevent="submitCite">
        <h3>选中引证：{{ citeTarget.片段编号 }}（{{ citeTarget.版本 }}）</h3>
        <p class="panel-desc">
          合同 {{ citeTarget.合同编号 }}（标识 {{ citeTarget.合同标识 }}）· {{ citeTarget.案例名称 }} ·
          {{ citeTarget.责任主体 }} · {{ citeTarget.触发条件 }} · {{ citeTarget.结论 }}
        </p>
        <label class="create-field">
          <span>经办人</span>
          <input v-model="citeHandler" data-testid="cite-handler" required />
        </label>
        <label class="check-field">
          <input v-model="citeAuthorize" data-testid="cite-authorize" type="checkbox" />
          授权旧例失效时使用已登记的唯一接替片段（有限接替授权）
        </label>
        <div class="page-actions">
          <button class="btn" type="button" @click="citeTarget = null">取消</button>
          <button class="btn primary" data-testid="cite-submit" type="submit">提交人工复核</button>
        </div>
      </form>
    </div>

    <p v-if="message" class="panel-message" data-testid="precedent-message">{{ message }}</p>
    <p v-if="errorMessage" class="error-text" data-testid="precedent-error">{{ errorMessage }}</p>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'

import {
  authorizeCitation,
  citationEvidence,
  createCitation,
  listCitations,
  listContractFragments,
  registerSuccessor,
  reselectCitation,
  reviseFragment,
  revokeFragment,
  searchPrecedents,
  signCitation,
} from '@/api/precedent'
import type {
  CitationView,
  ContractFragments,
  EvidenceView,
  FragmentView,
  SearchResult,
} from '@/api/precedent'

const riskQuery = ref('故意违约赔偿')
const searchResult = ref<SearchResult | null>(null)
const searched = ref(false)
const citeTarget = ref<FragmentView | null>(null)
const citeHandler = ref('经办人')
const citeAuthorize = ref(false)
const contractKey = ref('')
const contractEvidence = ref<ContractFragments | null>(null)
const citations = ref<CitationView[]>([])
const evidence = ref<EvidenceView | null>(null)
const message = ref('')
const errorMessage = ref('')

function report(ok: boolean, text: string) {
  if (ok) {
    message.value = text
    errorMessage.value = ''
  } else {
    errorMessage.value = text
    message.value = ''
  }
}

async function runSearch() {
  try {
    searchResult.value = await searchPrecedents(riskQuery.value.trim())
    searched.value = true
    errorMessage.value = ''
  } catch (error) {
    report(false, error instanceof Error ? error.message : '先例检索失败')
  }
}

function openCite(item: FragmentView) {
  citeTarget.value = item
  citeAuthorize.value = false
}

async function submitCite() {
  if (!citeTarget.value) return
  const result = await createCitation(
    citeTarget.value.片段ID,
    citeAuthorize.value,
    citeHandler.value.trim(),
  )
  report(result.ok, result.message)
  if (result.ok) {
    citeTarget.value = null
    await reloadCitations()
  }
}

async function openContract() {
  if (!contractKey.value.trim()) return
  try {
    contractEvidence.value = await listContractFragments(contractKey.value.trim())
    errorMessage.value = ''
  } catch (error) {
    contractEvidence.value = null
    report(false, error instanceof Error ? error.message : '片段证据读取失败')
  }
}

async function revoke(frag: FragmentView) {
  const result = await revokeFragment(frag.片段ID)
  report(result.ok, result.message)
  await openContract()
}

async function register(frag: FragmentView) {
  const input = window.prompt(`为 ${frag.片段编号} 登记唯一接替，输入接替片段ID`)
  if (!input) return
  const result = await registerSuccessor(frag.片段ID, Number(input))
  report(result.ok, result.message)
  await openContract()
}

async function revise(frag: FragmentView) {
  const subject = window.prompt('责任主体（留空不改）', frag.责任主体) ?? ''
  const trigger = window.prompt('触发条件（留空不改）', frag.触发条件) ?? ''
  const conclusion = window.prompt('结论（留空不改）', frag.结论) ?? ''
  const changes: Record<string, string> = {}
  if (subject.trim() && subject !== frag.责任主体) changes.责任主体 = subject.trim()
  if (trigger.trim() && trigger !== frag.触发条件) changes.触发条件 = trigger.trim()
  if (conclusion.trim() && conclusion !== frag.结论) changes.结论 = conclusion.trim()
  if (!Object.keys(changes).length) return
  const result = await reviseFragment(frag.片段ID, changes)
  report(result.ok, result.message)
  await openContract()
}

async function sign(cite: CitationView) {
  const result = await signCitation(cite.引证ID, '复核人')
  report(result.ok, result.message)
  await reloadCitations()
}

async function toggleAuthorize(cite: CitationView) {
  const result = await authorizeCitation(cite.引证ID, !cite.有限接替授权)
  report(result.ok, result.message)
  await reloadCitations()
}

async function reselect(cite: CitationView) {
  const input = window.prompt(`重选引证（当前 ${cite.原片段编号}），输入新片段ID`)
  if (!input) return
  const authorize = window.confirm('是否授权旧例失效时使用已登记的唯一接替片段？')
  const result = await reselectCitation(cite.引证ID, Number(input), authorize)
  report(result.ok, result.message)
  await reloadCitations()
}

async function openEvidence(cite: CitationView) {
  try {
    evidence.value = await citationEvidence(cite.引证ID)
    errorMessage.value = ''
  } catch (error) {
    report(false, error instanceof Error ? error.message : '回查失败')
  }
}

async function reloadCitations() {
  try {
    const result = await listCitations()
    citations.value = result.items
  } catch (error) {
    report(false, error instanceof Error ? error.message : '引证列表读取失败')
  }
}

onMounted(reloadCitations)
</script>

<style scoped>
.precedent-panel {
  margin-top: 20px;
  border-top: 2px solid var(--border);
  padding-top: 12px;
}
.panel-block {
  margin-bottom: 18px;
}
.panel-block h4 {
  margin: 10px 0 8px;
}
.panel-desc {
  color: var(--muted);
  font-size: 12px;
}
.excluded-line {
  color: #b42318;
  font-size: 12px;
  margin: 4px 0;
}
.muted {
  color: var(--muted);
  font-size: 12px;
  display: block;
}
.check-field {
  display: flex;
  gap: 8px;
  align-items: center;
  margin-bottom: 12px;
  font-size: 13px;
}
.panel-message {
  color: #175849;
  font-size: 13px;
}
.evidence-block {
  background: #fff;
  border: 1px solid var(--border);
  border-radius: 8px;
  padding: 12px;
}
.evidence-grid {
  display: grid;
  grid-template-columns: 140px 1fr;
  gap: 6px 12px;
  font-size: 13px;
}
.evidence-grid dt {
  color: var(--muted);
}
.evidence-grid dd {
  margin: 0;
}
.trace-line {
  margin: 2px 0;
  font-size: 12px;
}
</style>
