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
            报名截止前可使用同一邮箱重新提交以修改礼物信息（将覆盖原记录，并需重新审核）。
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
            <div v-if="(submittedSummary?.image_count || 0) > 0">
              <span>审核附图</span>
              <strong>{{ submittedSummary?.image_count }} 张</strong>
            </div>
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
              <span class="form-hint">最多 25 字</span>
            </label>
            <input
              id="submit-nickname"
              v-model="nickname"
              type="text"
              maxlength="25"
              class="form-input"
              placeholder="揭晓时向配对伙伴展示的称呼"
              :disabled="submitting"
              required
            />
          </div>

          <div class="form-group">
            <label class="form-label" for="submit-short">
              <span>简短礼物描述</span>
              <span class="form-hint">揭晓时展示给收礼人（≤50 字）</span>
            </label>
            <input
              id="submit-short"
              v-model="shortDescription"
              type="text"
              maxlength="50"
              class="form-input"
              placeholder="例如：圣诞老人手办 / 拐杖糖套装"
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

            <div class="image-upload-section">
              <div class="image-upload-header">
                <span>补充图片（可选，仅审核可见）</span>
                <span class="form-hint">{{ selectedImages.length }} / {{ MAX_IMAGES }} 张 · 单张 ≤ 10MB</span>
              </div>

              <div class="image-grid">
                <div
                  v-for="(item, index) in selectedImages"
                  :key="item.id"
                  class="image-tile"
                >
                  <img :src="item.previewUrl" :alt="item.file.name" class="image-tile__img" />
                  <span class="image-tile__size">{{ formatFileSize(item.file.size) }}</span>
                  <button
                    type="button"
                    class="image-tile__remove"
                    aria-label="移除图片"
                    :disabled="submitting"
                    @click="removeImage(index)"
                  >
                    <X :size="13" />
                  </button>
                </div>

                <label
                  v-if="selectedImages.length < MAX_IMAGES"
                  class="image-add-tile"
                  :class="{ 'image-add-tile--disabled': submitting }"
                >
                  <input
                    ref="fileInputRef"
                    type="file"
                    accept="image/jpeg,image/png,image/webp,image/gif"
                    multiple
                    class="sr-only"
                    :disabled="submitting"
                    @change="handleFilesSelected"
                  />
                  <ImagePlus :size="20" />
                  <span>上传图片</span>
                </label>
              </div>
              <p class="image-upload-tip">支持 JPG、PNG、WebP、GIF，单张不超过 10MB。</p>
            </div>
          </div>

          <button type="submit" class="btn-primary" :disabled="submitting || !canSubmit">
            {{ submitButtonLabel }}
          </button>

          <div v-if="submitting && selectedImages.length > 0" class="upload-progress-wrap">
            <div class="upload-progress-track">
              <div
                class="upload-progress-bar"
                :style="{ width: `${uploadProgress ?? 0}%` }"
              />
            </div>
            <p class="upload-progress-hint">
              正在上传 {{ selectedImages.length }} 张附图，网络较慢时可能需要数分钟，请耐心等待不要关闭页面。
            </p>
          </div>
        </form>
      </div>
    </div>
  </Transition>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { CheckCircle2, ImagePlus, X } from 'lucide-vue-next'
import { api, ApiError, type SubmissionSummary } from '../api/client'
import OtpEmailField from './OtpEmailField.vue'

const MAX_IMAGES = 5
const MAX_IMAGE_BYTES = 10 * 1024 * 1024
const ALLOWED_MIME_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp', 'image/gif'])

interface SelectedImageItem {
  id: string
  file: File
  previewUrl: string
}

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
const selectedImages = ref<SelectedImageItem[]>([])
const fileInputRef = ref<HTMLInputElement | null>(null)

const submitting = ref(false)
const uploadProgress = ref<number | null>(null)
const errorMsg = ref('')
const successMessage = ref('')
const submittedSummary = ref<SubmissionSummary | null>(null)

function clearSelectedImages() {
  for (const item of selectedImages.value) {
    URL.revokeObjectURL(item.previewUrl)
  }
  selectedImages.value = []
}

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

onBeforeUnmount(() => {
  clearSelectedImages()
})

function formatFileSize(bytes: number): string {
  if (bytes >= 1024 * 1024) {
    return `${(bytes / (1024 * 1024)).toFixed(1)}MB`
  }
  return `${Math.max(1, Math.round(bytes / 1024))}KB`
}

function handleFilesSelected(event: Event) {
  const input = event.target as HTMLInputElement
  const files = Array.from(input.files || [])
  input.value = ''
  if (!files.length) return

  errorMsg.value = ''
  const errors: string[] = []
  let remaining = MAX_IMAGES - selectedImages.value.length

  for (const file of files) {
    if (remaining <= 0) {
      errors.push(`最多只能上传 ${MAX_IMAGES} 张图片，超出部分未添加。`)
      break
    }
    if (file.type && !ALLOWED_MIME_TYPES.has(file.type.toLowerCase())) {
      errors.push(`「${file.name}」格式不支持（仅支持 JPG、PNG、WebP、GIF）。`)
      continue
    }
    if (file.size === 0) {
      errors.push(`「${file.name}」文件为空，已跳过。`)
      continue
    }
    if (file.size > MAX_IMAGE_BYTES) {
      errors.push(`「${file.name}」超过 10MB 大小限制，已跳过。`)
      continue
    }
    selectedImages.value.push({
      id: `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
      file,
      previewUrl: URL.createObjectURL(file),
    })
    remaining -= 1
  }

  if (errors.length > 0) {
    errorMsg.value = errors[0]
  }
}

function removeImage(index: number) {
  const [removed] = selectedImages.value.splice(index, 1)
  if (removed) {
    URL.revokeObjectURL(removed.previewUrl)
  }
}

const canSubmit = computed(() => {
  return (
    email.value.trim().length > 0 &&
    otpCode.value.length === 6 &&
    nickname.value.trim().length > 0 &&
    shortDescription.value.trim().length > 0 &&
    detailedDescription.value.trim().length > 0
  )
})

const submitButtonLabel = computed(() => {
  if (!submitting.value) return '确认提交礼物'
  if (selectedImages.value.length > 0 && uploadProgress.value !== null) {
    if (uploadProgress.value < 100) {
      return `正在上传图片 ${uploadProgress.value}%...`
    }
    return '上传完成，正在保存...'
  }
  return '正在提交...'
})

async function handleSubmit() {
  errorMsg.value = ''
  if (!canSubmit.value) {
    errorMsg.value = '请完整填写所有必填项和 6 位验证码。'
    return
  }

  submitting.value = true
  uploadProgress.value = selectedImages.value.length > 0 ? 0 : null
  try {
    const res = await api.submitGift(
      {
        email: email.value.trim(),
        otp_code: otpCode.value.trim(),
        nickname: nickname.value.trim(),
        short_description: shortDescription.value.trim(),
        detailed_description: detailedDescription.value.trim(),
        images: selectedImages.value.map((item) => item.file),
      },
      (pct) => {
        uploadProgress.value = pct
      },
    )
    successMessage.value = res.message
    submittedSummary.value = res.submission
    clearSelectedImages()
    emit('submitted')
  } catch (err) {
    errorMsg.value = err instanceof ApiError ? err.message : '提交失败，请稍后重试。'
  } finally {
    submitting.value = false
    uploadProgress.value = null
  }
}

function handleDone() {
  nickname.value = ''
  shortDescription.value = ''
  detailedDescription.value = ''
  otpCode.value = ''
  clearSelectedImages()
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

.image-upload-section {
  margin-top: 12px;
  padding: 12px 13px;
  border-radius: 12px;
  background: #fff9f0;
  border: 1px dashed rgba(176, 118, 42, 0.36);
}

.image-upload-header {
  display: flex;
  justify-content: space-between;
  align-items: baseline;
  gap: 8px;
  margin-bottom: 10px;
  font-size: 13px;
  font-weight: 600;
  color: #5f2428;
}

.image-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(78px, 1fr));
  gap: 9px;
}

.image-tile {
  position: relative;
  aspect-ratio: 1;
  border-radius: 10px;
  overflow: hidden;
  border: 1px solid rgba(135, 44, 50, 0.18);
  background: #f5ebe0;
}

.image-tile__img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.image-tile__size {
  position: absolute;
  left: 4px;
  bottom: 4px;
  padding: 1px 5px;
  border-radius: 6px;
  background: rgba(34, 6, 10, 0.72);
  color: #fff8ee;
  font-size: 10.5px;
  line-height: 1.4;
}

.image-tile__remove {
  position: absolute;
  top: 4px;
  right: 4px;
  width: 21px;
  height: 21px;
  border-radius: 999px;
  border: none;
  background: rgba(34, 6, 10, 0.74);
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 0;
}

.image-tile__remove:hover:not(:disabled) {
  background: #a61420;
}

.image-add-tile {
  aspect-ratio: 1;
  border-radius: 10px;
  border: 1px dashed rgba(152, 16, 26, 0.32);
  background: #ffffff;
  color: #8c0f19;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.16s ease, border-color 0.16s ease;
}

.image-add-tile:hover:not(.image-add-tile--disabled) {
  background: #fff3e6;
  border-color: #a91520;
}

.image-add-tile--disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

.image-upload-tip {
  margin: 8px 0 0;
  font-size: 11.5px;
  color: #8f6b6d;
}

.upload-progress-wrap {
  margin-top: 12px;
}

.upload-progress-track {
  height: 6px;
  border-radius: 999px;
  background: rgba(152, 16, 26, 0.12);
  overflow: hidden;
}

.upload-progress-bar {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #a8131d, #d69c32);
  transition: width 0.2s ease;
}

.upload-progress-hint {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.5;
  color: #7c5255;
  text-align: center;
}
</style>
