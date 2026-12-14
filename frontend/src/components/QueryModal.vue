<template>
  <Transition name="fade-modal">
    <div v-if="open" class="modal-backdrop" @click.self="$emit('close')">
      <div
        class="modal-card"
        :class="{ 'modal-card--wide': Boolean(result?.match) }"
        role="dialog"
        aria-modal="true"
        aria-labelledby="query-modal-title"
      >
        <button type="button" class="modal-close" aria-label="关闭" @click="$emit('close')">
          <X :size="18" />
        </button>

        <div class="modal-header">
          <h2 id="query-modal-title" class="modal-title">
            {{ isRevealedPhase ? '揭晓我的圣诞礼物' : '查询审核状态' }}
          </h2>
          <p class="modal-subtitle">
            {{
              isRevealedPhase
                ? '验证您提交表单时使用的邮箱，查看送礼对象与即将收到的惊喜。'
                : '输入您的邮箱并完成验证码校验，查看当前表单审核进度。'
            }}
          </p>
        </div>

        <!-- Step 1: OTP verification -->
        <form v-if="!result" @submit.prevent="handleQuery">
          <div v-if="errorMsg" class="alert-box alert-box--error">{{ errorMsg }}</div>

          <OtpEmailField
            v-model:email="email"
            v-model:otp-code="otpCode"
            purpose="query"
            :disabled="loading"
            @error="(msg) => (errorMsg = msg)"
          />

          <button type="submit" class="btn-primary" :disabled="loading || !canQuery">
            {{ loading ? '正在查询...' : isRevealedPhase ? '立即揭晓' : '查询状态' }}
          </button>
        </form>

        <!-- Step 2A: Revealed & Matched (Plan A: Give To + Receive From) -->
        <div v-else-if="result.match" class="reveal-result">
          <div class="reveal-greeting">
            <Sparkles :size="18" />
            <span>圣诞快乐，<strong>{{ result.submission.nickname }}</strong>！以下是你的专属配对：</span>
          </div>

          <div class="match-grid">
            <!-- Who you give your gift to -->
            <section class="match-card match-card--give">
              <div class="match-badge">
                <Send :size="15" />
                <span>你要把礼物送给</span>
              </div>
              <div class="match-person">{{ result.match.give_to.nickname }}</div>
              <div class="match-email-row">
                <span class="match-email">{{ result.match.give_to.email }}</span>
                <button
                  type="button"
                  class="copy-btn"
                  @click="copyEmail(result.match.give_to.email, 'give')"
                >
                  <Check v-if="copiedKey === 'give'" :size="14" />
                  <Copy v-else :size="14" />
                  <span>{{ copiedKey === 'give' ? '已复制' : '复制' }}</span>
                </button>
              </div>
              <div class="match-footnote">
                请将你准备的「{{ result.submission.short_description }}」送给 TA
              </div>
            </section>

            <!-- Who gives their gift to you -->
            <section class="match-card match-card--receive">
              <div class="match-badge match-badge--gold">
                <Gift :size="15" />
                <span>你将收到谁的礼物</span>
              </div>
              <div class="match-person">{{ result.match.receive_from.nickname }}</div>
              <div class="match-email-row">
                <span class="match-email">{{ result.match.receive_from.email }}</span>
                <button
                  type="button"
                  class="copy-btn"
                  @click="copyEmail(result.match.receive_from.email, 'receive')"
                >
                  <Check v-if="copiedKey === 'receive'" :size="14" />
                  <Copy v-else :size="14" />
                  <span>{{ copiedKey === 'receive' ? '已复制' : '复制' }}</span>
                </button>
              </div>
              <div class="gift-preview">
                <span class="gift-preview-label">TA 准备的礼物</span>
                <p class="gift-preview-text">{{ result.match.receive_from.short_description }}</p>
              </div>
            </section>
          </div>

          <div v-if="result.event_location" class="location-reminder">
            活动地点：{{ result.event_location }}
          </div>

          <div class="result-actions">
            <button type="button" class="btn-secondary" @click="resetQuery">切换邮箱查询</button>
            <button type="button" class="btn-primary result-close-btn" @click="$emit('close')">
              收下这份惊喜
            </button>
          </div>
        </div>

        <!-- Step 2B: Pre-reveal status or non-approved participant -->
        <div v-else class="status-result">
          <div class="status-pill" :class="`status-pill--${result.submission.status}`">
            {{ statusLabel(result.submission.status) }}
          </div>

          <div class="status-details">
            <div><span>昵称</span><strong>{{ result.submission.nickname }}</strong></div>
            <div><span>邮箱</span><strong>{{ result.submission.email }}</strong></div>
            <div><span>礼物简述</span><strong>{{ result.submission.short_description }}</strong></div>
            <div v-if="result.submission.image_count > 0">
              <span>审核附图</span>
              <strong>{{ result.submission.image_count }} 张</strong>
            </div>
          </div>

          <div
            v-if="result.submission.status === 'pending'"
            class="alert-box alert-box--info"
          >
            您的礼物表单正在等待管理员审核，审核结果将第一时间发送至您的邮箱。
            <template v-if="result.phase === 'open'">如需更改，可在报名截止前修改并重新提交。</template>
          </div>

          <div
            v-else-if="result.submission.status === 'approved'"
            class="alert-box alert-box--success"
          >
            您的礼物已通过审核！请静候 <strong>{{ formatDateTimeCn(result.reveal_time) }}</strong> 的揭晓时刻，届时将发送邮件提醒您回到本页面查看。
            <template v-if="result.phase === 'open'">若在报名截止前修改礼物信息，需重新通过审核。</template>
          </div>

          <div v-else class="alert-box alert-box--error">
            <div class="reject-heading">未通过原因</div>
            <div class="reject-reason">{{ result.submission.rejection_reason || '请修改礼物信息后重新提交。' }}</div>
          </div>

          <div class="result-actions">
            <button type="button" class="btn-secondary" @click="resetQuery">重新查询</button>
            <button
              v-if="result.submission.status === 'rejected' && result.phase === 'open'"
              type="button"
              class="btn-primary result-close-btn"
              @click="$emit('resubmit', result.submission.email)"
            >
              修改并重新提交
            </button>
            <template v-else-if="result.phase === 'open'">
              <button
                type="button"
                class="btn-secondary"
                @click="$emit('resubmit', result.submission.email)"
              >
                修改礼物信息
              </button>
              <button
                type="button"
                class="btn-primary result-close-btn"
                @click="$emit('close')"
              >
                我知道了
              </button>
            </template>
            <button
              v-else
              type="button"
              class="btn-primary result-close-btn"
              @click="$emit('close')"
            >
              我知道了
            </button>
          </div>
        </div>
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Check, Copy, Gift, Send, Sparkles, X } from 'lucide-vue-next'
import { api, ApiError, type EventPhase, type QueryResult, type SubmissionStatus } from '../api/client'
import { formatDateTimeCn } from '../utils/time'
import OtpEmailField from './OtpEmailField.vue'

const props = defineProps<{
  open: boolean
  phase: EventPhase
}>()

defineEmits<{
  close: []
  resubmit: [email: string]
}>()

const email = ref('')
const otpCode = ref('')
const loading = ref(false)
const errorMsg = ref('')
const result = ref<QueryResult | null>(null)
const copiedKey = ref<'give' | 'receive' | ''>('')

const isRevealedPhase = computed(() => props.phase === 'revealed')
const canQuery = computed(() => email.value.trim().length > 0 && otpCode.value.length === 6)

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      errorMsg.value = ''
      otpCode.value = ''
      result.value = null
      copiedKey.value = ''
    }
  },
)

function statusLabel(status: SubmissionStatus): string {
  if (status === 'approved') return '审核已通过'
  if (status === 'rejected') return '审核未通过'
  return '等待管理员审核'
}

async function handleQuery() {
  errorMsg.value = ''
  if (!canQuery.value) {
    errorMsg.value = '请填写邮箱地址和 6 位验证码。'
    return
  }

  loading.value = true
  try {
    result.value = await api.queryStatus({
      email: email.value.trim(),
      otp_code: otpCode.value.trim(),
    })
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : '查询失败，请稍后重试。'
  } finally {
    loading.value = false
  }
}

function resetQuery() {
  result.value = null
  otpCode.value = ''
  errorMsg.value = ''
}

async function copyEmail(value: string, key: 'give' | 'receive') {
  try {
    await navigator.clipboard.writeText(value)
    copiedKey.value = key
    window.setTimeout(() => {
      if (copiedKey.value === key) copiedKey.value = ''
    }, 1800)
  } catch {
    // Fallback ignored silently if clipboard API is unavailable
  }
}
</script>

<style scoped>
.reveal-greeting {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 15px;
  border-radius: 14px;
  background: linear-gradient(135deg, rgba(168, 19, 29, 0.08), rgba(214, 156, 50, 0.14));
  color: #6f1018;
  font-size: 14.5px;
  margin-bottom: 18px;
}

.match-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}

.match-card {
  border-radius: 16px;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.match-card--give {
  background: #ffffff;
  border: 1px solid rgba(152, 16, 26, 0.2);
}

.match-card--receive {
  background: linear-gradient(180deg, #fffcf3 0%, #fff4dd 100%);
  border: 1px solid rgba(204, 146, 36, 0.42);
}

.match-badge {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  align-self: flex-start;
  padding: 4px 10px;
  border-radius: 999px;
  font-size: 12.5px;
  font-weight: 600;
  color: #8f0e18;
  background: rgba(152, 16, 26, 0.09);
}

.match-badge--gold {
  color: #87550a;
  background: rgba(214, 156, 50, 0.2);
}

.match-person {
  font-size: 22px;
  font-weight: 700;
  color: #3f1115;
  word-break: break-word;
}

.match-email-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  background: rgba(90, 20, 26, 0.04);
  border-radius: 10px;
  padding: 8px 10px;
}

.match-email {
  font-size: 13px;
  color: #5c3134;
  word-break: break-all;
}

.copy-btn {
  flex-shrink: 0;
  display: inline-flex;
  align-items: center;
  gap: 4px;
  border: 1px solid rgba(135, 44, 50, 0.2);
  background: #ffffff;
  color: #7c0c15;
  border-radius: 8px;
  padding: 4px 8px;
  font-size: 12px;
  font-weight: 600;
}

.copy-btn:hover {
  background: #fdf2f2;
}

.match-footnote {
  margin-top: auto;
  padding-top: 8px;
  border-top: 1px dashed rgba(135, 44, 50, 0.16);
  font-size: 13px;
  line-height: 1.55;
  color: #754e50;
}

.gift-preview {
  margin-top: 4px;
  padding: 12px 13px;
  border-radius: 12px;
  background: rgba(255, 255, 255, 0.8);
  border: 1px solid rgba(204, 146, 36, 0.28);
}

.gift-preview-label {
  display: block;
  font-size: 12px;
  font-weight: 600;
  color: #936213;
  margin-bottom: 4px;
}

.gift-preview-text {
  margin: 0;
  font-size: 15px;
  font-weight: 600;
  color: #46171b;
  line-height: 1.55;
  word-break: break-word;
}

.location-reminder {
  text-align: center;
  font-size: 13px;
  color: #7d5355;
  margin-bottom: 16px;
}

.status-pill {
  display: inline-flex;
  align-items: center;
  padding: 6px 14px;
  border-radius: 999px;
  font-size: 13.5px;
  font-weight: 700;
  margin-bottom: 16px;
}

.status-pill--pending {
  background: #fef3dc;
  color: #935c0b;
}

.status-pill--approved {
  background: #e7f6ec;
  color: #166534;
}

.status-pill--rejected {
  background: #fdecec;
  color: #991b1b;
}

.status-details {
  background: #ffffff;
  border: 1px solid rgba(135, 44, 50, 0.14);
  border-radius: 14px;
  padding: 14px 16px;
  margin-bottom: 16px;
  display: grid;
  gap: 10px;
  font-size: 14px;
}

.status-details > div {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.status-details span {
  color: #8a6466;
  flex-shrink: 0;
}

.status-details strong {
  color: #3e1418;
  text-align: right;
  word-break: break-word;
}

.reject-heading {
  font-weight: 700;
  margin-bottom: 4px;
}

.reject-reason {
  white-space: pre-wrap;
}

.result-actions {
  display: flex;
  gap: 10px;
  margin-top: 18px;
}

.result-close-btn {
  flex: 1;
}

@media (max-width: 600px) {
  .match-grid {
    grid-template-columns: 1fr;
  }

  .result-actions {
    flex-direction: column-reverse;
  }
}
</style>
