<template>
  <div class="home-page">
    <FestiveBackdrop :paused="submitModalOpen || queryModalOpen" />

    <main class="hero-stage">
      <!-- Exaggerated two-line brush calligraphy title -->
      <h1 class="hero-title" aria-label="Gift Exchange">
        <span class="hero-title__line hero-title__line--first">Gift</span>
        <span class="hero-title__line hero-title__line--second">Exchange</span>
      </h1>

      <!-- Permanent, prominent reveal-time centerpiece across all phases -->
      <section class="reveal-spotlight" aria-label="揭晓时刻">
        <div class="reveal-spotlight__eyebrow">
          <span class="hairline" />
          <span>{{ phaseEyebrow }}</span>
          <span class="hairline" />
        </div>

        <div v-if="status" class="reveal-spotlight__time">
          <span class="reveal-date">{{ heroRevealTime.dateText }}</span>
          <span v-if="heroRevealTime.timeText" class="reveal-clock">{{ heroRevealTime.timeText }}</span>
        </div>
        <div v-else-if="!loadError" class="reveal-spotlight__time reveal-spotlight__time--loading">
          <span>加载中...</span>
        </div>

        <p v-if="status?.event_location" class="reveal-spotlight__location">
          {{ status.event_location }}
        </p>
      </section>

      <!-- Approved participant counter -->
      <p class="approved-counter" v-if="status">
        已有 <span class="approved-counter__num">{{ status.approved_count }}</span> 人参与活动
      </p>
      <p v-else-if="loadError" class="load-error">
        {{ loadError }}
        <button type="button" class="retry-inline" @click="fetchStatus">重试</button>
      </p>

      <!-- Single clean primary action tailored to current phase -->
      <div v-if="status" class="cta-zone">
        <template v-if="status.phase === 'open'">
          <button type="button" class="hero-cta" @click="openSubmitModal('')">
            <Gift :size="19" />
            <span>提交礼物</span>
          </button>
          <button type="button" class="secondary-link" @click="queryModalOpen = true">
            已提交？查询审核状态
          </button>
          <p class="deadline-caption">报名截止：{{ formatDateTimeCn(status.submission_deadline) }}</p>
        </template>

        <template v-else-if="status.phase === 'waiting'">
          <button type="button" class="hero-cta" @click="queryModalOpen = true">
            <Search :size="18" />
            <span>查询审核状态</span>
          </button>
          <p class="deadline-caption">
            {{
              status.awaiting_match
                ? '管理员正在完成最终配对，惊喜即将揭晓'
                : '报名已截止，请静候揭晓时刻'
            }}
          </p>
        </template>

        <template v-else>
          <button type="button" class="hero-cta hero-cta--gold" @click="queryModalOpen = true">
            <Sparkles :size="19" />
            <span>查看揭晓结果</span>
          </button>
          <p class="deadline-caption">验证您的邮箱，揭晓送礼对象与即将收到的礼物</p>
        </template>
      </div>
    </main>

    <!-- Quiet corner link to Admin Dashboard -->
    <router-link to="/admin" class="admin-whisper" title="管理员入口">
      管理
    </router-link>

    <SubmitModal
      :open="submitModalOpen"
      :initial-email="resubmitEmail"
      @close="submitModalOpen = false"
      @submitted="fetchStatus"
    />

    <QueryModal
      :open="queryModalOpen"
      :phase="status?.phase || 'open'"
      @close="queryModalOpen = false"
      @resubmit="handleSwitchToResubmit"
    />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Gift, Search, Sparkles } from 'lucide-vue-next'
import { api, ApiError, type PublicStatus } from '../api/client'
import FestiveBackdrop from '../components/FestiveBackdrop.vue'
import QueryModal from '../components/QueryModal.vue'
import SubmitModal from '../components/SubmitModal.vue'
import { formatDateTimeCn, formatHeroDate } from '../utils/time'

const status = ref<PublicStatus | null>(null)
const loadError = ref('')

const submitModalOpen = ref(false)
const queryModalOpen = ref(false)
const resubmitEmail = ref('')

const heroRevealTime = computed(() => {
  if (!status.value) return { dateText: '', timeText: '' }
  return formatHeroDate(status.value.reveal_time)
})

const phaseEyebrow = computed(() => {
  if (!status.value) return '揭晓时刻'
  if (status.value.phase === 'revealed') return '惊喜已揭晓'
  if (status.value.phase === 'waiting') {
    return status.value.awaiting_match ? '即将揭晓 · 揭晓时刻' : '报名已截止 · 揭晓时刻'
  }
  return '揭晓时刻'
})

async function fetchStatus() {
  loadError.value = ''
  try {
    status.value = await api.getPublicStatus()
  } catch (err) {
    loadError.value = err instanceof ApiError ? err.message : '服务暂不可用，请稍后重试。'
  }
}

function openSubmitModal(email: string) {
  resubmitEmail.value = email
  submitModalOpen.value = true
}

function handleSwitchToResubmit(email: string) {
  queryModalOpen.value = false
  openSubmitModal(email)
}

onMounted(() => {
  fetchStatus()
})
</script>

<style scoped>
.home-page {
  position: relative;
  min-height: 100dvh;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: clamp(28px, 6vh, 64px) clamp(20px, 5vw, 48px);
  overflow-x: hidden;
}

.hero-stage {
  position: relative;
  z-index: 2;
  width: 100%;
  max-width: 680px;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
}

/* Exaggerated two-line brush calligraphy title matching Image 3 */
.hero-title {
  margin: 0 0 clamp(18px, 3.2vh, 32px);
  font-family: var(--font-brush);
  font-weight: 400;
  line-height: 1.06;
  user-select: none;
  display: flex;
  flex-direction: column;
  align-items: center;
}

.hero-title__line {
  display: block;
  padding: 0.08em 0.2em 0.16em;
  background: linear-gradient(180deg, #fff6c2 0%, #fbd14e 52%, #e09f24 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  filter: drop-shadow(0 8px 22px rgba(42, 4, 8, 0.55))
    drop-shadow(0 0 26px rgba(251, 209, 78, 0.24));
}

.hero-title__line--first {
  font-size: clamp(4.6rem, 15vw, 8.8rem);
  transform: rotate(-3deg) translateX(-0.04em);
}

.hero-title__line--second {
  font-size: clamp(4.2rem, 13.5vw, 8.2rem);
  margin-top: -0.34em;
  transform: rotate(-2deg);
}

/* Permanent, prominent reveal-time display (bold and serene across all phases) */
.reveal-spotlight {
  margin-bottom: clamp(18px, 3vh, 28px);
  display: flex;
  flex-direction: column;
  align-items: center;
}

.reveal-spotlight__eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  font-size: clamp(12.5px, 1.8vw, 14px);
  letter-spacing: 0.24em;
  text-indent: 0.24em;
  color: #f8dfa3;
  margin-bottom: 10px;
  font-weight: 500;
}

.hairline {
  display: inline-block;
  width: clamp(22px, 5vw, 44px);
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(248, 223, 163, 0.72), transparent);
}

.reveal-spotlight__time {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: baseline;
  justify-content: center;
  gap: 0.35em 0.55em;
  font-family: var(--font-serif);
  font-size: clamp(1.85rem, 5.2vw, 3.05rem);
  font-weight: 700;
  letter-spacing: 0.08em;
  font-variant-numeric: tabular-nums;
  color: #fffaf0;
  text-shadow:
    0 4px 20px rgba(34, 2, 6, 0.55),
    0 0 28px rgba(251, 209, 78, 0.22);
}

.reveal-spotlight__time--loading {
  font-size: 1.25rem;
  opacity: 0.75;
}

.reveal-clock {
  color: #ffe394;
}

.reveal-spotlight__location {
  margin: 8px 0 0;
  font-family: var(--font-cn-brush);
  font-size: clamp(1.05rem, 2.5vw, 1.32rem);
  letter-spacing: 0.14em;
  color: rgba(255, 240, 212, 0.88);
  text-shadow: 0 2px 10px rgba(34, 2, 6, 0.45);
}

/* Approved count */
.approved-counter {
  margin: 0 0 clamp(26px, 4.4vh, 40px);
  font-size: clamp(15px, 2.2vw, 17px);
  letter-spacing: 0.06em;
  color: rgba(255, 244, 228, 0.9);
  text-shadow: 0 2px 12px rgba(34, 2, 6, 0.4);
}

.approved-counter__num {
  font-family: var(--font-serif);
  font-size: 1.38em;
  font-weight: 700;
  color: #ffe28a;
  padding: 0 4px;
}

.load-error {
  margin: 0 0 24px;
  font-size: 14px;
  color: #ffd7d7;
}

.retry-inline {
  margin-left: 8px;
  border: 1px solid rgba(255, 232, 168, 0.5);
  background: transparent;
  color: #ffe8a8;
  border-radius: 999px;
  padding: 3px 12px;
  font-size: 13px;
}

/* Single focused CTA area */
.cta-zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
}

.hero-cta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-width: clamp(210px, 52vw, 256px);
  padding: 15px 34px;
  border-radius: 999px;
  border: 1px solid rgba(255, 236, 179, 0.72);
  background: linear-gradient(180deg, #fffdf7 0%, #f9ebd2 100%);
  color: #7e0b14;
  font-size: 16.5px;
  font-weight: 700;
  letter-spacing: 0.08em;
  box-shadow:
    0 14px 36px rgba(28, 2, 5, 0.45),
    0 0 0 1px rgba(255, 255, 255, 0.5) inset;
  transition: transform 0.2s ease, box-shadow 0.2s ease, filter 0.2s ease;
}

.hero-cta:hover {
  transform: translateY(-2px);
  box-shadow:
    0 18px 42px rgba(28, 2, 5, 0.52),
    0 0 24px rgba(255, 224, 130, 0.35);
}

.hero-cta:active {
  transform: translateY(0);
}

.hero-cta--gold {
  border-color: rgba(255, 245, 206, 0.85);
  background: linear-gradient(135deg, #ffe799 0%, #f5c348 52%, #e09c24 100%);
  color: #4b090e;
  box-shadow:
    0 14px 38px rgba(28, 2, 5, 0.48),
    0 0 28px rgba(248, 204, 88, 0.42);
}

.secondary-link {
  border: none;
  background: transparent;
  padding: 6px 12px;
  font-size: 14px;
  letter-spacing: 0.04em;
  color: rgba(255, 238, 206, 0.84);
  text-decoration: underline;
  text-underline-offset: 5px;
  text-decoration-color: rgba(255, 226, 152, 0.42);
  transition: color 0.18s ease, text-decoration-color 0.18s ease;
}

.secondary-link:hover {
  color: #fff8e6;
  text-decoration-color: rgba(255, 226, 152, 0.9);
}

.deadline-caption {
  margin: 2px 0 0;
  font-size: 13px;
  letter-spacing: 0.05em;
  color: rgba(255, 232, 204, 0.68);
}

.admin-whisper {
  position: fixed;
  left: 16px;
  bottom: 14px;
  z-index: 5;
  font-size: 12px;
  letter-spacing: 0.08em;
  text-decoration: none;
  color: rgba(255, 236, 204, 0.32);
  padding: 4px 8px;
  border-radius: 8px;
  transition: color 0.18s ease, background 0.18s ease;
}

.admin-whisper:hover {
  color: rgba(255, 236, 204, 0.85);
  background: rgba(255, 255, 255, 0.08);
}

@media (max-width: 640px) {
  .home-page {
    padding-top: max(74px, env(safe-area-inset-top));
    padding-bottom: max(76px, env(safe-area-inset-bottom));
  }
}
</style>
