<template>
  <div class="otp-block">
    <div class="form-group">
      <label class="form-label" :for="emailId">
        <span>邮箱地址</span>
        <span class="form-hint">作为唯一识别凭证</span>
      </label>
      <div class="email-row">
        <input
          :id="emailId"
          type="email"
          class="form-input"
          :value="email"
          placeholder="name@example.com"
          autocomplete="email"
          :disabled="disabled"
          @input="$emit('update:email', ($event.target as HTMLInputElement).value)"
        />
        <button
          type="button"
          class="btn-otp"
          :disabled="disabled || sending || cooldown > 0 || !isValidEmail"
          @click="handleSendOtp"
        >
          <span v-if="sending">发送中...</span>
          <span v-else-if="cooldown > 0">{{ cooldown }}s 后重发</span>
          <span v-else>获取验证码</span>
        </button>
      </div>
      <p v-if="otpNotice" class="otp-notice">{{ otpNotice }}</p>
    </div>

    <div class="form-group">
      <label class="form-label" :for="codeId">
        <span>邮箱验证码</span>
        <span class="form-hint">6 位数字</span>
      </label>
      <input
        :id="codeId"
        type="text"
        inputmode="numeric"
        maxlength="6"
        autocomplete="one-time-code"
        class="form-input otp-input"
        :value="otpCode"
        placeholder="请输入 6 位验证码"
        :disabled="disabled"
        @input="handleCodeInput"
      />
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref } from 'vue'
import { api, ApiError } from '../api/client'

const props = defineProps<{
  email: string
  otpCode: string
  purpose: 'submit' | 'query'
  disabled?: boolean
}>()

const emit = defineEmits<{
  'update:email': [value: string]
  'update:otpCode': [value: string]
  error: [message: string]
}>()

const emailId = `email-${props.purpose}`
const codeId = `otp-${props.purpose}`

const sending = ref(false)
const cooldown = ref(0)
const otpNotice = ref('')
let timer: number | null = null

const isValidEmail = computed(() => /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(props.email.trim()))

function startCooldown(seconds: number) {
  cooldown.value = seconds
  if (timer !== null) {
    window.clearInterval(timer)
  }
  timer = window.setInterval(() => {
    if (cooldown.value <= 1) {
      cooldown.value = 0
      if (timer !== null) {
        window.clearInterval(timer)
        timer = null
      }
    } else {
      cooldown.value -= 1
    }
  }, 1000)
}

async function handleSendOtp() {
  emit('error', '')
  otpNotice.value = ''
  const target = props.email.trim()
  if (!isValidEmail.value) {
    emit('error', '请输入有效的邮箱地址。')
    return
  }

  sending.value = true
  try {
    const res = await api.sendOtp(target, props.purpose)
    otpNotice.value = res.message
    startCooldown(res.cooldown_seconds || 60)
  } catch (err) {
    const message = err instanceof ApiError ? err.message : '验证码发送失败，请稍后重试。'
    emit('error', message)
  } finally {
    sending.value = false
  }
}

function handleCodeInput(event: Event) {
  const raw = (event.target as HTMLInputElement).value
  const digits = raw.replace(/\D/g, '').slice(0, 6)
  emit('update:otpCode', digits)
}

onBeforeUnmount(() => {
  if (timer !== null) {
    window.clearInterval(timer)
  }
})
</script>

<style scoped>
.email-row {
  display: flex;
  gap: 8px;
}

.email-row .form-input {
  flex: 1;
  min-width: 0;
}

.btn-otp {
  flex-shrink: 0;
  white-space: nowrap;
  border: 1px solid rgba(152, 16, 26, 0.28);
  background: #fff7eb;
  color: #8c0f19;
  font-size: 13.5px;
  font-weight: 600;
  padding: 0 14px;
  border-radius: 12px;
  transition: background 0.16s ease, border-color 0.16s ease, opacity 0.16s ease;
}

.btn-otp:hover:not(:disabled) {
  background: #fcebd2;
  border-color: rgba(152, 16, 26, 0.45);
}

.btn-otp:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.otp-notice {
  margin: 6px 2px 0;
  font-size: 12.5px;
  color: #166534;
  line-height: 1.5;
}

.otp-input {
  letter-spacing: 0.28em;
  font-variant-numeric: tabular-nums;
  font-weight: 600;
}

@media (max-width: 440px) {
  .email-row {
    flex-direction: column;
  }
  .btn-otp {
    padding: 10px 14px;
  }
}
</style>
