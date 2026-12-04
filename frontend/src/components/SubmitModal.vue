<template>
  <Transition name="fade-modal">
    <div v-if="open" class="modal-backdrop" @click.self="$emit('close')">
      <div class="modal-card" role="dialog" aria-modal="true" aria-labelledby="submit-modal-title">
        <button type="button" class="modal-close" aria-label="关闭" @click="$emit('close')">
          <X :size="18" />
        </button>

        <div class="modal-header">
          <h2 id="submit-modal-title" class="modal-title">提交我的圣诞礼物</h2>
          <p class="modal-subtitle">
            每个邮箱仅可提交一次（若审核未通过，可重新提交并覆盖原记录）。
          </p>
        </div>

        <div v-if="successMessage" class="success-state">
          <div class="success-icon">
            <CheckCircle2 :size="36" />
          </div>
          <h3>提交成功</h3>
          <p class="success-copy">{{ successMessage }}</p>
          <div class="summary-strip">
            <div><span>昵称</span><strong>{{ submittedSummary?.nickname }}</strong></div>
            <div><span>礼物简述</span><strong>{{ submittedSummary?.short_description }}</strong></div>
          </div>
          <button type="button" class="btn-primary" @click="handleDone">完成</button>
        </div>

        <form v-else @submit.prevent="handleSubmit">
          <div v-if="errorMsg" class="alert-box alert-box--error">{{ errorMsg }}</div>

          <OtpEmailField
            v-model:email="email"
            v-model:otp-code="otpCode"
            purpose="submit"
            :disabled="submitting"
            @error="(msg) => (errorMsg = msg)"
          />

          <div class="form-group">
            <label class="form-label" for="submit-nickname">
              <span>你的昵称</span>
              <span class="form-hint">最多 40 字</span>
            </label>
            <input
              id="submit-nickname"
              v-model="nickname"
              type="text"
              maxlength="40"
              class="form-input"
              placeholder="揭晓时向配对伙伴展示的称呼"
              :disabled="submitting"
              required
            />
          </div>

          <div class="form-group">
            <label class="form-label" for="submit-short">
              <span>简短礼物描述</span>
              <span class="form-hint">揭晓时展示给收礼人（≤120 字）</span>
            </label>
            <input
              id="submit-short"
              v-model="shortDescription"
              type="text"
              maxlength="120"
              class="form-input"
              placeholder="例如：手工针织暖冬围巾 / 圣诞限定香薰蜡烛"
              :disabled="submitting"
              required
            />
          </div>

          <div class="form-group">
            <label class="form-label" for="submit-detail">
              <span>详细礼物描述</span>
              <span class="form-hint">仅管理员审核可见</span>
            </label>
            <textarea
              id="submit-detail"
              v-model="detailedDescription"
              maxlength="2000"
              class="form-textarea"
              placeholder="请详细说明礼物的具体内容、全新状态或特点，帮助管理员完成审核（不会向其他参与者公开）。"
              :disabled="submitting"
              required
            />
          </div>

          <button type="submit" class="btn-primary" :disabled="submitting || !canSubmit">
            {{ submitting ? '正在提交...' : '确认提交礼物' }}
          </button>
        </form>
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { CheckCircle2, X } from 'lucide-vue-next'
import { api, ApiError, type SubmissionSummary } from '../api/client'
import OtpEmailField from './OtpEmailField.vue'

const props = defineProps<{
  open: boolean
  initialEmail?: string
}>()

const emit = defineEmits<{
  close: []
  submitted: []
}>()

const email = ref('')
const otpCode = ref('')
const nickname = ref('')
const shortDescription = ref('')
const detailedDescription = ref('')

const submitting = ref(false)
const errorMsg = ref('')
const successMessage = ref('')
const submittedSummary = ref<SubmissionSummary | null>(null)

watch(
  () => props.open,
  (isOpen) => {
    if (isOpen) {
      errorMsg.value = ''
      successMessage.value = ''
      submittedSummary.value = null
      otpCode.value = ''
      if (props.initialEmail) {
        email.value = props.initialEmail
      }
    }
  },
)

const canSubmit = computed(() => {
  return (
    email.value.trim().length > 0 &&
    otpCode.value.length === 6 &&
    nickname.value.trim().length > 0 &&
    shortDescription.value.trim().length > 0 &&
    detailedDescription.value.trim().length > 0
  )
})

async function handleSubmit() {
  errorMsg.value = ''
  if (!canSubmit.value) {
    errorMsg.value = '请完整填写所有必填项和 6 位验证码。'
    return
  }

  submitting.value = true
  try {
    const res = await api.submitGift({
      email: email.value.trim(),
      otp_code: otpCode.value.trim(),
      nickname: nickname.value.trim(),
      short_description: shortDescription.value.trim(),
      detailed_description: detailedDescription.value.trim(),
    })
    successMessage.value = res.message
    submittedSummary.value = res.submission
    emit('submitted')
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : '提交失败，请稍后重试。'
  } finally {
    submitting.value = false
  }
}

function handleDone() {
  nickname.value = ''
  shortDescription.value = ''
  detailedDescription.value = ''
  otpCode.value = ''
  emit('close')
}
</script>

<style scoped>
.success-state {
  text-align: center;
  padding: 8px 4px 4px;
}

.success-icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  border-radius: 999px;
  background: #eaf8ee;
  color: #166534;
  margin-bottom: 12px;
}

.success-state h3 {
  margin: 0 0 8px;
  font-size: 20px;
  color: #5b1117;
}

.success-copy {
  margin: 0 0 20px;
  font-size: 14px;
  line-height: 1.65;
  color: var(--ink-muted);
}

.summary-strip {
  text-align: left;
  background: #fff7ea;
  border: 1px solid rgba(214, 156, 50, 0.35);
  border-radius: 14px;
  padding: 14px 16px;
  margin-bottom: 20px;
  display: grid;
  gap: 8px;
  font-size: 14px;
}

.summary-strip > div {
  display: flex;
  justify-content: space-between;
  gap: 12px;
}

.summary-strip span {
  color: #8c6466;
  flex-shrink: 0;
}

.summary-strip strong {
  color: #46171b;
  text-align: right;
  word-break: break-word;
}
</style>
