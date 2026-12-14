<template>
  <div class="admin-page">
    <!-- Login Screen -->
    <div v-if="!token" class="admin-login-wrap">
      <div class="admin-login-card">
        <div class="login-brand">Gift Exchange</div>
        <h1>管理员后台</h1>
        <p class="login-sub">请输入管理员超级密码以审核礼物表单与管理揭晓流程。</p>

        <div v-if="loginError" class="alert-box alert-box--error">{{ loginError }}</div>

        <form @submit.prevent="handleLogin">
          <div class="form-group">
            <label class="form-label" for="admin-pwd">超级密码</label>
            <input
              id="admin-pwd"
              v-model="password"
              type="password"
              class="form-input"
              placeholder="输入管理员密码"
              autocomplete="current-password"
              required
            />
          </div>
          <button type="submit" class="btn-primary" :disabled="loggingIn || !password">
            {{ loggingIn ? '正在验证...' : '进入管理后台' }}
          </button>
        </form>

        <router-link to="/" class="back-home-link">← 返回活动首页</router-link>
      </div>
    </div>

    <!-- Authenticated Dashboard -->
    <div v-else class="admin-shell">
      <header class="admin-topbar">
        <div class="admin-topbar__left">
          <span class="topbar-brand">Gift Exchange</span>
          <span class="topbar-tag">管理员后台</span>
          <span v-if="overview" class="phase-badge" :class="`phase-badge--${overview.phase}`">
            {{ phaseText(overview.phase) }}
          </span>
        </div>
        <div class="admin-topbar__right">
          <router-link to="/" class="top-btn">前台首页</router-link>
          <button type="button" class="top-btn" :disabled="loadingOverview" @click="loadOverview">
            <RefreshCw :size="15" :class="{ spin: loadingOverview }" />
            <span>刷新</span>
          </button>
          <button type="button" class="top-btn top-btn--danger" @click="logout">退出</button>
        </div>
      </header>

      <div class="admin-body">
        <div v-if="toastMessage" class="alert-box" :class="`alert-box--${toastKind}`">
          {{ toastMessage }}
        </div>

        <!-- Compact summary bar -->
        <section v-if="overview" class="summary-bar">
          <div class="summary-metric">
            <span>待审核</span>
            <strong class="metric-amber">{{ overview.pending_count }}</strong>
          </div>
          <div class="summary-metric">
            <span>已通过</span>
            <strong class="metric-green">{{ overview.approved_count }}</strong>
          </div>
          <div class="summary-metric">
            <span>未通过</span>
            <strong class="metric-red">{{ overview.rejected_count }}</strong>
          </div>
          <div class="summary-metric">
            <span>已配对</span>
            <strong>{{ overview.matched_count }}</strong>
          </div>
          <div class="summary-metric">
            <span>揭晓邮件已发</span>
            <strong>{{ overview.notified_count }} / {{ overview.matched_count }}</strong>
          </div>
        </section>

        <!-- Clean 3-tab navigation -->
        <nav class="tab-nav">
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'review' }"
            @click="activeTab = 'review'"
          >
            表单审核 ({{ overview?.submissions.length ?? 0 }})
          </button>
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'match' }"
            @click="activeTab = 'match'"
          >
            手动配对与揭晓
          </button>
          <button
            type="button"
            class="tab-btn"
            :class="{ active: activeTab === 'settings' }"
            @click="activeTab = 'settings'"
          >
            活动时间配置
          </button>
        </nav>

        <!-- TAB 1: Review Submissions -->
        <section v-if="activeTab === 'review' && overview" class="panel">
          <div class="filter-bar">
            <button
              v-for="f in statusFilters"
              :key="f.value"
              type="button"
              class="filter-pill"
              :class="{ active: statusFilter === f.value }"
              @click="statusFilter = f.value"
            >
              {{ f.label }} ({{ countByFilter(f.value) }})
            </button>
          </div>

          <p v-if="filteredSubmissions.length === 0" class="empty-state">
            当前筛选条件下暂无表单记录。
          </p>

          <div v-else class="submission-list">
            <article v-for="item in filteredSubmissions" :key="item.id" class="sub-card">
              <div class="sub-card__head">
                <div>
                  <h3 class="sub-name">{{ item.nickname }}</h3>
                  <div class="sub-meta">
                    <span>{{ item.email }}</span>
                    <span>·</span>
                    <span>更新于 {{ formatDateTimeCn(item.updated_at) }}</span>
                  </div>
                </div>
                <span class="sub-status" :class="`sub-status--${item.status}`">
                  {{ statusCn(item.status) }}
                </span>
              </div>

              <div class="sub-desc-grid">
                <div class="desc-box">
                  <span class="desc-label">简短礼物描述（揭晓时展示给收礼人）</span>
                  <p>{{ item.short_description }}</p>
                </div>
                <div class="desc-box desc-box--detail">
                  <span class="desc-label">详细礼物描述（仅管理员审核可见）</span>
                  <p>{{ item.detailed_description }}</p>

                  <div v-if="item.images.length > 0" class="admin-img-section">
                    <span class="admin-img-caption">审核附图（{{ item.images.length }} 张，点击查看大图）</span>
                    <div class="admin-img-grid">
                      <button
                        v-for="(img, idx) in item.images"
                        :key="img.id"
                        type="button"
                        class="admin-img-thumb"
                        :title="`${img.original_name} (${formatFileSize(img.size_bytes)})`"
                        @click="openLightbox(item.images, idx)"
                      >
                        <img
                          v-if="imageBlobUrls[img.id]"
                          :src="imageBlobUrls[img.id]"
                          :alt="img.original_name"
                        />
                        <span v-else-if="imageErrors[img.id]" class="admin-img-fallback">点击重试</span>
                        <span v-else class="admin-img-fallback">加载中...</span>
                      </button>
                    </div>
                  </div>
                </div>
              </div>

              <div v-if="item.status === 'rejected' && item.rejection_reason" class="reject-note">
                <strong>拒绝原因：</strong>{{ item.rejection_reason }}
              </div>

              <!-- Action bar (disabled once revealed) -->
              <div v-if="overview.phase !== 'revealed'" class="sub-actions">
                <template v-if="rejectingId === item.id">
                  <div class="reject-inline">
                    <textarea
                      v-model="rejectReasonInput"
                      class="form-textarea reject-textarea"
                      placeholder="请说明拒绝原因，该原因将随邮件发送给参与者..."
                    />
                    <div class="reject-inline__btns">
                      <button type="button" class="btn-secondary" @click="cancelReject">取消</button>
                      <button
                        type="button"
                        class="action-btn action-btn--reject"
                        :disabled="busyId === item.id || !rejectReasonInput.trim()"
                        @click="confirmReject(item.id)"
                      >
                        {{ busyId === item.id ? '处理中...' : '确认拒绝并发送邮件' }}
                      </button>
                    </div>
                  </div>
                </template>
                <template v-else>
                  <button
                    v-if="item.status !== 'approved'"
                    type="button"
                    class="action-btn action-btn--approve"
                    :disabled="busyId === item.id"
                    @click="handleApprove(item.id)"
                  >
                    {{ busyId === item.id ? '处理中...' : '通过审核' }}
                  </button>
                  <button
                    type="button"
                    class="action-btn action-btn--reject-outline"
                    :disabled="busyId === item.id"
                    @click="startReject(item.id, item.rejection_reason || '')"
                  >
                    {{ item.status === 'rejected' ? '修改拒绝原因' : '拒绝' }}
                  </button>
                </template>
              </div>
            </article>
          </div>
        </section>

        <!-- TAB 2: Manual Matching & Reveal Notification -->
        <section v-if="activeTab === 'match' && overview" class="panel">
          <div class="match-control-box">
            <h3>手动生成单向配对</h3>
            <p class="panel-hint">
              算法保证每位审核通过的参与者向他人送出一份礼物，同时收到另一位伙伴的礼物（无人抽到自己，允许局部两人互换）。
              揭晓时刻到达前，用户无法查看到配对结果。
            </p>

            <div class="match-meta-list">
              <div>报名截止：<strong>{{ formatDateTimeCn(overview.submission_deadline) }}</strong></div>
              <div>揭晓时刻：<strong>{{ formatDateTimeCn(overview.reveal_time) }}</strong></div>
              <div>
                配对状态：
                <strong>
                  {{
                    overview.matching_generated_at
                      ? `已生成（${formatDateTimeCn(overview.matching_generated_at)}，共 ${overview.matched_count} 人）`
                      : '尚未生成'
                  }}
                </strong>
              </div>
            </div>

            <div v-if="overview.phase !== 'revealed'" class="match-guards">
              <label v-if="isBeforeDeadline" class="checkbox-row">
                <input v-model="allowBeforeDeadline" type="checkbox" />
                <span>当前尚未到达报名截止时间，确认提前锁定报名并手动配对</span>
              </label>
              <label v-if="overview.pending_count > 0" class="checkbox-row">
                <input v-model="allowWithPending" type="checkbox" />
                <span>仍有 {{ overview.pending_count }} 份表单待审核，确认忽略它们并仅对已通过者配对</span>
              </label>
            </div>

            <div class="match-btn-row">
              <button
                type="button"
                class="btn-primary inline-btn"
                :disabled="matchingBusy || overview.phase === 'revealed' || overview.approved_count < 2"
                @click="handleTriggerMatch"
              >
                {{
                  matchingBusy
                    ? '配对计算中...'
                    : overview.matching_generated_at
                      ? '重新生成配对'
                      : '立即手动配对'
                }}
              </button>

              <button
                type="button"
                class="btn-secondary"
                :disabled="notifyingBusy || overview.phase !== 'revealed' || overview.matched_count === 0"
                @click="handleNotifyReveal"
              >
                {{ notifyingBusy ? '发送中...' : '发送 / 补发揭晓通知邮件' }}
              </button>
            </div>

            <p v-if="overview.approved_count < 2" class="panel-warn">
              至少需要 2 位审核通过的参与者才能执行配对。
            </p>
            <p v-if="overview.phase === 'revealed'" class="panel-hint" style="margin-top: 10px">
              已进入揭晓阶段，配对已锁定；系统后台会自动发送揭晓提醒邮件，您也可以点击右侧按钮手动补发未成功送达的邮件。
            </p>
          </div>

          <div v-if="overview.assignments.length > 0" class="table-wrap">
            <table class="match-table">
              <thead>
                <tr>
                  <th>送礼人</th>
                  <th>礼物简述</th>
                  <th>收礼人</th>
                  <th>揭晓通知邮件</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="a in overview.assignments" :key="a.giver_id">
                  <td>
                    <div class="cell-name">{{ a.giver_nickname }}</div>
                    <div class="cell-email">{{ a.giver_email }}</div>
                  </td>
                  <td>{{ a.giver_short_description }}</td>
                  <td>
                    <div class="cell-name">{{ a.receiver_nickname }}</div>
                    <div class="cell-email">{{ a.receiver_email }}</div>
                  </td>
                  <td>
                    <span v-if="a.reveal_notified_at" class="sent-tag">
                      已发 · {{ formatDateTimeCn(a.reveal_notified_at) }}
                    </span>
                    <span v-else class="unsent-tag">待发送</span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>

        <!-- TAB 3: Schedule Settings -->
        <section v-if="activeTab === 'settings' && overview" class="panel">
          <form class="settings-form" @submit.prevent="handleSaveSettings">
            <h3>活动时间与首页展示配置</h3>
            <p class="panel-hint">
              揭晓时刻与活动地点将常驻并醒目展示在首页。所有时间均按北京时间（UTC+8）保存。
            </p>

            <div class="form-group">
              <label class="form-label" for="cfg-deadline">报名截止时间（UTC+8）</label>
              <input
                id="cfg-deadline"
                v-model="deadlineInput"
                type="datetime-local"
                class="form-input"
                required
              />
            </div>

            <div class="form-group">
              <label class="form-label" for="cfg-reveal">揭晓时刻（UTC+8）</label>
              <input
                id="cfg-reveal"
                v-model="revealInput"
                type="datetime-local"
                class="form-input"
                required
              />
            </div>

            <div class="form-group">
              <label class="form-label" for="cfg-location">
                <span>活动地点 / 副标题</span>
                <span class="form-hint">留空则不在首页显示</span>
              </label>
              <input
                id="cfg-location"
                v-model="locationInput"
                type="text"
                maxlength="120"
                class="form-input"
                placeholder="例如：公能楼 A203"
              />
            </div>

            <button type="submit" class="btn-primary inline-btn" :disabled="savingSettings">
              {{ savingSettings ? '保存中...' : '保存配置' }}
            </button>
          </form>
        </section>
      </div>
    </div>

    <!-- Full-screen Lightbox for inspecting submission review images -->
    <Transition name="fade-modal">
      <div
        v-if="lightboxImages.length > 0 && activeLightboxImage"
        class="lightbox-backdrop"
        @click.self="closeLightbox"
      >
        <button type="button" class="lightbox-close" aria-label="关闭大图" @click="closeLightbox">
          <X :size="22" />
        </button>

        <button
          v-if="lightboxImages.length > 1"
          type="button"
          class="lightbox-nav lightbox-nav--prev"
          aria-label="上一张"
          @click="stepLightbox(-1)"
        >
          <ChevronLeft :size="26" />
        </button>

        <div class="lightbox-stage">
          <img
            v-if="imageBlobUrls[activeLightboxImage.id]"
            :src="imageBlobUrls[activeLightboxImage.id]"
            :alt="activeLightboxImage.original_name"
            class="lightbox-img"
          />
          <div v-else-if="imageErrors[activeLightboxImage.id]" class="lightbox-loading">
            <p class="lightbox-error-text">图片加载失败（可能因服务器网络较慢导致）</p>
            <button
              type="button"
              class="lightbox-retry-btn"
              @click="loadSingleImage(activeLightboxImage.id)"
            >
              重新加载图片
            </button>
          </div>
          <div v-else class="lightbox-loading">图片加载中，请耐心等待...</div>
          <div class="lightbox-meta">
            <span>{{ activeLightboxImage.original_name }}</span>
            <span>·</span>
            <span>{{ formatFileSize(activeLightboxImage.size_bytes) }}</span>
            <span v-if="lightboxImages.length > 1">
              ({{ lightboxIndex + 1 }} / {{ lightboxImages.length }})
            </span>
          </div>
        </div>

        <button
          v-if="lightboxImages.length > 1"
          type="button"
          class="lightbox-nav lightbox-nav--next"
          aria-label="下一张"
          @click="stepLightbox(1)"
        >
          <ChevronRight :size="26" />
        </button>
      </div>
    </Transition>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref } from 'vue'
import { ChevronLeft, ChevronRight, RefreshCw, X } from 'lucide-vue-next'
import {
  api,
  ApiError,
  type AdminOverview,
  type AdminSubmissionImage,
  type EventPhase,
  type SubmissionStatus,
} from '../api/client'
import {
  formatDateTimeCn,
  isoToShanghaiLocalInput,
  shanghaiLocalInputToIso,
} from '../utils/time'

const STORAGE_KEY = 'nkisc_christmas_admin_token'

const token = ref<string>(window.sessionStorage.getItem(STORAGE_KEY) || '')
const password = ref('')
const loggingIn = ref(false)
const loginError = ref('')

const overview = ref<AdminOverview | null>(null)
const loadingOverview = ref(false)

const activeTab = ref<'review' | 'match' | 'settings'>('review')
const statusFilter = ref<'all' | SubmissionStatus>('pending')

const toastMessage = ref('')
const toastKind = ref<'success' | 'error' | 'info'>('info')

const busyId = ref<number | null>(null)
const rejectingId = ref<number | null>(null)
const rejectReasonInput = ref('')

const allowBeforeDeadline = ref(false)
const allowWithPending = ref(false)
const matchingBusy = ref(false)
const notifyingBusy = ref(false)

const deadlineInput = ref('')
const revealInput = ref('')
const locationInput = ref('')
const savingSettings = ref(false)

const imageBlobUrls = reactive<Record<number, string>>({})
const imageErrors = reactive<Record<number, boolean>>({})
const loadingImageIds = new Set<number>()

const lightboxImages = ref<AdminSubmissionImage[]>([])
const lightboxIndex = ref(0)

const activeLightboxImage = computed(() => lightboxImages.value[lightboxIndex.value] || null)

function formatFileSize(bytes: number): string {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
  }
  return `${Math.max(1, Math.round(bytes / 1024))} KB`
}

function revokeAllImageUrls() {
  for (const key of Object.keys(imageBlobUrls)) {
    const id = Number(key)
    URL.revokeObjectURL(imageBlobUrls[id])
    delete imageBlobUrls[id]
  }
  for (const key of Object.keys(imageErrors)) {
    delete imageErrors[Number(key)]
  }
  loadingImageIds.clear()
}

const IMAGE_PREFETCH_CONCURRENCY = 2

async function loadSingleImage(imageId: number, authToken: string = token.value) {
  if (!authToken || imageBlobUrls[imageId] || loadingImageIds.has(imageId)) return
  loadingImageIds.add(imageId)
  delete imageErrors[imageId]
  try {
    const url = await api.adminFetchImageBlobUrl(authToken, imageId)
    if (token.value === authToken) {
      imageBlobUrls[imageId] = url
      delete imageErrors[imageId]
    } else {
      URL.revokeObjectURL(url)
    }
  } catch {
    if (token.value === authToken) {
      imageErrors[imageId] = true
    }
  } finally {
    loadingImageIds.delete(imageId)
  }
}

async function prefetchSubmissionImages(data: AdminOverview) {
  const validIds: number[] = []
  const validIdSet = new Set<number>()
  for (const sub of data.submissions) {
    for (const img of sub.images) {
      if (!validIdSet.has(img.id)) {
        validIdSet.add(img.id)
        validIds.push(img.id)
      }
    }
  }

  // Revoke any cached blob URLs for images that were deleted/overwritten
  for (const key of Object.keys(imageBlobUrls)) {
    const id = Number(key)
    if (!validIdSet.has(id)) {
      URL.revokeObjectURL(imageBlobUrls[id])
      delete imageBlobUrls[id]
      delete imageErrors[id]
    }
  }

  const currentToken = token.value
  if (!currentToken || validIds.length === 0) return

  // Limit concurrent image downloads so slow server links are not saturated.
  const queue = validIds.filter((id) => !imageBlobUrls[id] && !loadingImageIds.has(id))
  const workerCount = Math.min(IMAGE_PREFETCH_CONCURRENCY, queue.length)
  await Promise.all(
    Array.from({ length: workerCount }, async () => {
      while (queue.length > 0 && token.value === currentToken) {
        const nextId = queue.shift()
        if (nextId !== undefined) {
          await loadSingleImage(nextId, currentToken)
        }
      }
    }),
  )
}

function openLightbox(images: AdminSubmissionImage[], index: number) {
  lightboxImages.value = images
  lightboxIndex.value = index
  const target = images[index]
  if (target && !imageBlobUrls[target.id]) {
    void loadSingleImage(target.id)
  }
}

function closeLightbox() {
  lightboxImages.value = []
  lightboxIndex.value = 0
}

function stepLightbox(delta: number) {
  const len = lightboxImages.value.length
  if (len <= 1) return
  lightboxIndex.value = (lightboxIndex.value + delta + len) % len
  const target = lightboxImages.value[lightboxIndex.value]
  if (target && !imageBlobUrls[target.id]) {
    void loadSingleImage(target.id)
  }
}

function handleKeydown(event: KeyboardEvent) {
  if (lightboxImages.value.length === 0) return
  if (event.key === 'Escape') closeLightbox()
  else if (event.key === 'ArrowLeft') stepLightbox(-1)
  else if (event.key === 'ArrowRight') stepLightbox(1)
}

const statusFilters: { value: 'all' | SubmissionStatus; label: string }[] = [
  { value: 'pending', label: '待审核' },
  { value: 'approved', label: '已通过' },
  { value: 'rejected', label: '未通过' },
  { value: 'all', label: '全部' },
]

const filteredSubmissions = computed(() => {
  if (!overview.value) return []
  if (statusFilter.value === 'all') return overview.value.submissions
  return overview.value.submissions.filter((s) => s.status === statusFilter.value)
})

const isBeforeDeadline = computed(() => {
  if (!overview.value) return false
  return new Date(overview.value.server_time).getTime() < new Date(overview.value.submission_deadline).getTime()
})

function countByFilter(val: 'all' | SubmissionStatus): number {
  if (!overview.value) return 0
  if (val === 'all') return overview.value.submissions.length
  if (val === 'pending') return overview.value.pending_count
  if (val === 'approved') return overview.value.approved_count
  return overview.value.rejected_count
}

function showToast(msg: string, kind: 'success' | 'error' | 'info' = 'success') {
  toastMessage.value = msg
  toastKind.value = kind
}

function phaseText(phase: EventPhase): string {
  if (phase === 'open') return '报名进行中'
  if (phase === 'waiting') return '等待揭晓'
  return '已揭晓'
}

function statusCn(status: SubmissionStatus): string {
  if (status === 'approved') return '已通过'
  if (status === 'rejected') return '未通过'
  return '待审核'
}

function logout() {
  closeLightbox()
  revokeAllImageUrls()
  token.value = ''
  overview.value = null
  window.sessionStorage.removeItem(STORAGE_KEY)
}

async function handleLogin() {
  loginError.value = ''
  loggingIn.value = true
  try {
    const res = await api.adminLogin(password.value)
    token.value = res.token
    window.sessionStorage.setItem(STORAGE_KEY, res.token)
    password.value = ''
    await loadOverview()
  } catch (err) {
    loginError.value = err instanceof ApiError ? err.message : '登录失败，请稍后重试。'
  } finally {
    loggingIn.value = false
  }
}

async function loadOverview() {
  if (!token.value) return
  loadingOverview.value = true
  try {
    const data = await api.adminOverview(token.value)
    overview.value = data
    deadlineInput.value = isoToShanghaiLocalInput(data.submission_deadline)
    revealInput.value = isoToShanghaiLocalInput(data.reveal_time)
    locationInput.value = data.event_location
    void prefetchSubmissionImages(data)
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      logout()
      loginError.value = err.message
    } else {
      showToast(err instanceof ApiError ? err.message : '加载数据失败', 'error')
    }
  } finally {
    loadingOverview.value = false
  }
}

async function handleApprove(id: number) {
  busyId.value = id
  try {
    const res = await api.adminApprove(token.value, id)
    if (res.mail_sent) {
      showToast(`${res.message}，审核通过通知邮件已发送。`, 'success')
    } else {
      showToast(`${res.message}，但通知邮件发送失败：${res.mail_error}`, 'info')
    }
    await loadOverview()
  } catch (err) {
    showToast(err instanceof ApiError ? err.message : '操作失败', 'error')
  } finally {
    busyId.value = null
  }
}

function startReject(id: number, currentReason: string) {
  rejectingId.value = id
  rejectReasonInput.value = currentReason
}

function cancelReject() {
  rejectingId.value = null
  rejectReasonInput.value = ''
}

async function confirmReject(id: number) {
  if (!rejectReasonInput.value.trim()) return
  busyId.value = id
  try {
    const res = await api.adminReject(token.value, id, rejectReasonInput.value.trim())
    cancelReject()
    if (res.mail_sent) {
      showToast(`${res.message}，拒绝原因已通过邮件发送。`, 'success')
    } else {
      showToast(`${res.message}，但邮件发送失败：${res.mail_error}`, 'info')
    }
    await loadOverview()
  } catch (err) {
    showToast(err instanceof ApiError ? err.message : '操作失败', 'error')
  } finally {
    busyId.value = null
  }
}

async function handleTriggerMatch() {
  matchingBusy.value = true
  try {
    const res = await api.adminTriggerMatch(token.value, {
      allow_before_deadline: allowBeforeDeadline.value,
      allow_with_pending: allowWithPending.value,
    })
    allowBeforeDeadline.value = false
    allowWithPending.value = false
    showToast(res.message, 'success')
    await loadOverview()
  } catch (err) {
    showToast(err instanceof ApiError ? err.message : '配对失败', 'error')
  } finally {
    matchingBusy.value = false
  }
}

async function handleNotifyReveal() {
  notifyingBusy.value = true
  try {
    const res = await api.adminNotifyReveal(token.value)
    const kind = res.failed_count > 0 ? 'info' : 'success'
    showToast(res.message, kind)
    await loadOverview()
  } catch (err) {
    showToast(err instanceof ApiError ? err.message : '发送揭晓通知失败', 'error')
  } finally {
    notifyingBusy.value = false
  }
}

async function handleSaveSettings() {
  savingSettings.value = true
  try {
    const res = await api.adminUpdateSettings(token.value, {
      submission_deadline: shanghaiLocalInputToIso(deadlineInput.value),
      reveal_time: shanghaiLocalInputToIso(revealInput.value),
      event_location: locationInput.value.trim(),
    })
    showToast(res.message, 'success')
    await loadOverview()
  } catch (err) {
    showToast(err instanceof ApiError ? err.message : '保存失败', 'error')
  } finally {
    savingSettings.value = false
  }
}

onMounted(() => {
  window.addEventListener('keydown', handleKeydown)
  if (token.value) {
    loadOverview()
  }
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', handleKeydown)
  revokeAllImageUrls()
})
</script>

<style scoped>
.admin-page {
  min-height: 100dvh;
  background: #f8f3ec;
  color: var(--ink);
}

/* Login */
.admin-login-wrap {
  min-height: 100dvh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px;
  background: radial-gradient(ellipse at 50% 35%, #8f0c16 0%, #3d050a 78%, #260306 100%);
}

.admin-login-card {
  width: 100%;
  max-width: 410px;
  background: #fffdf9;
  border-radius: 22px;
  border: 1px solid rgba(214, 156, 50, 0.45);
  padding: 32px 28px;
  box-shadow: 0 24px 60px rgba(15, 0, 3, 0.45);
}

.login-brand {
  font-family: var(--font-brush);
  font-size: 38px;
  line-height: 1;
  color: #9c111b;
  margin-bottom: 6px;
}

.admin-login-card h1 {
  margin: 0 0 8px;
  font-size: 22px;
  color: #461418;
}

.login-sub {
  margin: 0 0 22px;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.back-home-link {
  display: block;
  margin-top: 18px;
  text-align: center;
  font-size: 13.5px;
  color: #8c5a5c;
  text-decoration: none;
}

.back-home-link:hover {
  color: #8c0f19;
}

/* Authenticated Layout */
.admin-topbar {
  background: linear-gradient(135deg, #7c0b13 0%, #9b121c 100%);
  color: #fff8ee;
  padding: 14px clamp(16px, 4vw, 36px);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  box-shadow: 0 4px 16px rgba(52, 4, 8, 0.2);
}

.admin-topbar__left,
.admin-topbar__right {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.topbar-brand {
  font-family: var(--font-brush);
  font-size: 30px;
  line-height: 1;
  color: #ffe28a;
}

.topbar-tag {
  font-size: 14px;
  font-weight: 600;
  opacity: 0.92;
}

.phase-badge {
  font-size: 12px;
  font-weight: 600;
  padding: 3px 10px;
  border-radius: 999px;
}

.phase-badge--open {
  background: rgba(255, 232, 168, 0.2);
  color: #ffe8a8;
}

.phase-badge--waiting {
  background: rgba(255, 255, 255, 0.16);
  color: #fff3d6;
}

.phase-badge--revealed {
  background: #f5c348;
  color: #4f090e;
}

.top-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  border: 1px solid rgba(255, 236, 204, 0.32);
  background: rgba(255, 255, 255, 0.08);
  color: #fff8ee;
  text-decoration: none;
  border-radius: 999px;
  padding: 6px 14px;
  font-size: 13px;
}

.top-btn:hover {
  background: rgba(255, 255, 255, 0.18);
}

.top-btn--danger {
  border-color: rgba(255, 198, 198, 0.38);
}

.spin {
  animation: rotate 0.9s linear infinite;
}

@keyframes rotate {
  to {
    transform: rotate(360deg);
  }
}

.admin-body {
  max-width: 1020px;
  margin: 0 auto;
  padding: 24px clamp(16px, 4vw, 32px) 48px;
}

.summary-bar {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 12px;
  margin-bottom: 20px;
}

.summary-metric {
  background: #ffffff;
  border: 1px solid rgba(135, 44, 50, 0.12);
  border-radius: 14px;
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.summary-metric span {
  font-size: 12.5px;
  color: #845e60;
}

.summary-metric strong {
  font-size: 24px;
  color: #44161a;
}

.metric-amber {
  color: #b4690e !important;
}

.metric-green {
  color: #166534 !important;
}

.metric-red {
  color: #a61c24 !important;
}

.tab-nav {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 18px;
  border-bottom: 1px solid rgba(135, 44, 50, 0.14);
  padding-bottom: 12px;
}

.tab-btn {
  border: 1px solid transparent;
  background: transparent;
  color: #74494b;
  padding: 8px 16px;
  border-radius: 999px;
  font-size: 14.5px;
  font-weight: 600;
}

.tab-btn.active {
  background: #8f0e18;
  color: #fff8ee;
}

.panel {
  background: #ffffff;
  border: 1px solid rgba(135, 44, 50, 0.12);
  border-radius: 18px;
  padding: clamp(18px, 3vw, 26px);
}

.filter-bar {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 18px;
}

.filter-pill {
  border: 1px solid rgba(135, 44, 50, 0.18);
  background: #fffaf4;
  color: #6b3b3e;
  border-radius: 999px;
  padding: 6px 14px;
  font-size: 13px;
  font-weight: 600;
}

.filter-pill.active {
  background: #fbe8cf;
  border-color: #c78b2a;
  color: #5b1117;
}

.empty-state {
  text-align: center;
  padding: 36px 12px;
  color: #8f6b6d;
  font-size: 14.5px;
}

.submission-list {
  display: grid;
  gap: 14px;
}

.sub-card {
  border: 1px solid rgba(135, 44, 50, 0.14);
  background: #fffdf9;
  border-radius: 14px;
  padding: 18px;
}

.sub-card__head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 14px;
}

.sub-name {
  margin: 0;
  font-size: 17px;
  color: #3d1216;
}

.sub-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 4px;
  font-size: 13px;
  color: #845e60;
}

.sub-status {
  flex-shrink: 0;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 700;
}

.sub-status--pending {
  background: #fef3dc;
  color: #9a610b;
}

.sub-status--approved {
  background: #e7f6ec;
  color: #166534;
}

.sub-status--rejected {
  background: #fdecec;
  color: #991b1b;
}

.sub-desc-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
}

.desc-box {
  background: #ffffff;
  border: 1px solid rgba(135, 44, 50, 0.1);
  border-radius: 12px;
  padding: 12px 14px;
}

.desc-box--detail {
  background: #fcf7f0;
}

.desc-label {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: #8c6163;
  margin-bottom: 6px;
}

.desc-box p {
  margin: 0;
  font-size: 14px;
  line-height: 1.6;
  color: #3a1518;
  white-space: pre-wrap;
  word-break: break-word;
}

.reject-note {
  margin-top: 12px;
  padding: 10px 13px;
  border-radius: 10px;
  background: #fff1f1;
  color: #8f1d1d;
  font-size: 13.5px;
  white-space: pre-wrap;
}

.sub-actions {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed rgba(135, 44, 50, 0.14);
  display: flex;
  gap: 10px;
  flex-wrap: wrap;
}

.action-btn {
  border-radius: 999px;
  padding: 8px 18px;
  font-size: 13.5px;
  font-weight: 600;
  border: none;
}

.action-btn:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.action-btn--approve {
  background: #166534;
  color: #ffffff;
}

.action-btn--reject {
  background: #b91c1c;
  color: #ffffff;
}

.action-btn--reject-outline {
  background: #ffffff;
  border: 1px solid rgba(185, 28, 28, 0.35);
  color: #a61b1b;
}

.reject-inline {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.reject-textarea {
  min-height: 76px;
}

.reject-inline__btns {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

/* Match & Settings */
.match-control-box h3,
.settings-form h3 {
  margin: 0 0 6px;
  font-size: 18px;
  color: #5b1117;
}

.panel-hint {
  margin: 0 0 16px;
  font-size: 13.5px;
  line-height: 1.6;
  color: var(--ink-muted);
}

.panel-warn {
  margin: 12px 0 0;
  font-size: 13px;
  color: #b45309;
}

.match-meta-list {
  display: grid;
  gap: 8px;
  padding: 14px 16px;
  border-radius: 12px;
  background: #faf5ee;
  font-size: 14px;
  margin-bottom: 16px;
}

.match-guards {
  display: grid;
  gap: 8px;
  margin-bottom: 16px;
}

.checkbox-row {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13.5px;
  color: #6b2328;
  cursor: pointer;
}

.match-btn-row {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
}

.inline-btn {
  width: auto;
  min-width: 170px;
}

.table-wrap {
  margin-top: 24px;
  overflow-x: auto;
}

.match-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 14px;
}

.match-table th,
.match-table td {
  text-align: left;
  padding: 12px 10px;
  border-bottom: 1px solid rgba(135, 44, 50, 0.12);
}

.match-table th {
  font-size: 12.5px;
  color: #825b5d;
  background: #fbf6ef;
}

.cell-name {
  font-weight: 600;
  color: #3f1418;
}

.cell-email {
  font-size: 12.5px;
  color: #845e60;
}

.sent-tag {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 12px;
  background: #e7f6ec;
  color: #166534;
}

.unsent-tag {
  display: inline-block;
  padding: 3px 9px;
  border-radius: 999px;
  font-size: 12px;
  background: #fef3dc;
  color: #9a610b;
}

.settings-form {
  max-width: 480px;
}

.admin-img-section {
  margin-top: 12px;
  padding-top: 10px;
  border-top: 1px dashed rgba(135, 44, 50, 0.14);
}

.admin-img-caption {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: #8c6163;
  margin-bottom: 8px;
}

.admin-img-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(76px, 1fr));
  gap: 8px;
}

.admin-img-thumb {
  aspect-ratio: 1;
  padding: 0;
  border: 1px solid rgba(135, 44, 50, 0.18);
  border-radius: 10px;
  overflow: hidden;
  background: #f5ece2;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: transform 0.16s ease, box-shadow 0.16s ease;
}

.admin-img-thumb:hover {
  transform: translateY(-1px);
  box-shadow: 0 6px 14px rgba(60, 12, 16, 0.18);
}

.admin-img-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.admin-img-fallback {
  font-size: 11px;
  color: #8c6466;
}

.lightbox-backdrop {
  position: fixed;
  inset: 0;
  z-index: 60;
  background: rgba(16, 3, 5, 0.88);
  backdrop-filter: blur(6px);
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 24px 56px;
}

.lightbox-stage {
  max-width: min(92vw, 1000px);
  max-height: 88dvh;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
}

.lightbox-img {
  max-width: 100%;
  max-height: calc(88dvh - 44px);
  border-radius: 12px;
  box-shadow: 0 20px 56px rgba(0, 0, 0, 0.55);
  object-fit: contain;
}

.lightbox-loading {
  color: #fff3dc;
  font-size: 15px;
  padding: 40px;
  text-align: center;
}

.lightbox-error-text {
  margin: 0 0 14px;
  color: #ffd8d8;
}

.lightbox-retry-btn {
  border: 1px solid rgba(255, 224, 150, 0.55);
  background: rgba(168, 19, 29, 0.85);
  color: #fff8ea;
  border-radius: 999px;
  padding: 8px 20px;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
}

.lightbox-retry-btn:hover {
  background: #be1a25;
}

.lightbox-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  color: rgba(255, 244, 224, 0.86);
  font-size: 13px;
}

.lightbox-close,
.lightbox-nav {
  position: fixed;
  border: 1px solid rgba(255, 236, 204, 0.28);
  background: rgba(28, 6, 9, 0.72);
  color: #fff8ee;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.lightbox-close {
  top: 18px;
  right: 18px;
  width: 42px;
  height: 42px;
}

.lightbox-nav {
  top: 50%;
  transform: translateY(-50%);
  width: 44px;
  height: 44px;
}

.lightbox-nav--prev {
  left: 16px;
}

.lightbox-nav--next {
  right: 16px;
}

.lightbox-close:hover,
.lightbox-nav:hover {
  background: rgba(156, 17, 27, 0.85);
}

@media (max-width: 720px) {
  .sub-desc-grid {
    grid-template-columns: 1fr;
  }
  .lightbox-backdrop {
    padding: 18px 14px;
  }
}
</style>
