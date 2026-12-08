<template>
  <div class="home-page">
    <FestiveBackdrop :paused="modalsOpen" :show-corners="false" />
    <SnowfallCanvas :paused="modalsOpen" />

    <!-- First-fold full-viewport Hero Screen -->
    <section class="hero-screen" aria-label="活动主视觉">
      <img
        :src="cornerTopLeft"
        alt=""
        class="hero-corner hero-corner--top-left"
        draggable="false"
        aria-hidden="true"
      />
      <img
        :src="cornerBottomRight"
        alt=""
        class="hero-corner hero-corner--bottom-right"
        draggable="false"
        aria-hidden="true"
      />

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

        <!-- CTA area tailored to current phase -->
        <div v-if="status" class="cta-zone">
          <template v-if="status.phase === 'open'">
            <div class="cta-row">
              <button type="button" class="hero-cta hero-cta--gold-pill" @click="openSubmitModal('')">
                <Gift :size="18" :stroke-width="2" />
                <span>提交礼物</span>
                <ArrowRight :size="17" :stroke-width="2" class="hero-cta__arrow" />
              </button>
              <button type="button" class="hero-cta-secondary" @click="queryModalOpen = true">
                <span>查询审核状态</span>
              </button>
            </div>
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
                  ? '正在完成最终配对，惊喜即将揭晓'
                  : '报名已截止，请静候揭晓时刻'
              }}
            </p>
          </template>

          <template v-else>
            <button type="button" class="hero-cta hero-cta--gold-pill" @click="queryModalOpen = true">
              <Sparkles :size="19" />
              <span>查看揭晓结果</span>
              <ArrowRight :size="17" :stroke-width="2" class="hero-cta__arrow" />
            </button>
            <p class="deadline-caption">验证您的邮箱，揭晓送礼对象与即将收到的礼物</p>
          </template>
        </div>
      </main>

      <!-- Centered downward scroll prompt at the bottom of the first screen -->
      <button
        type="button"
        class="scroll-cue"
        aria-label="向下滚动查看更多内容"
        @click="scrollToContent"
      >
        <span class="scroll-cue__label">向下探索</span>
        <span class="scroll-cue__icon" aria-hidden="true">
          <ChevronDown :size="20" :stroke-width="1.8" />
        </span>
      </button>
    </section>

    <!-- Below-the-fold editorial content -->
    <div class="content-flow">
      <!-- Festive side-peeking ornaments framing the scrolled sections -->
      <img
        :src="sideLeftOrnament"
        alt=""
        class="side-ornament side-ornament--left"
        draggable="false"
        loading="lazy"
        aria-hidden="true"
      />
      <img
        :src="sideRightOrnament"
        alt=""
        class="side-ornament side-ornament--right"
        draggable="false"
        loading="lazy"
        aria-hidden="true"
      />

      <div class="section-divider" aria-hidden="true">
        <span class="section-divider__line" />
        <span class="section-divider__diamond" />
        <span class="section-divider__line" />
      </div>

      <NicknameCloud
        :nicknames="approvedNicknames"
        :approved-count="status?.approved_count ?? 0"
      />

      <div class="section-divider" aria-hidden="true">
        <span class="section-divider__line" />
        <span class="section-divider__diamond" />
        <span class="section-divider__line" />
      </div>

      <ExchangeProcess />

      <div class="section-divider" aria-hidden="true">
        <span class="section-divider__line" />
        <span class="section-divider__diamond" />
        <span class="section-divider__line" />
      </div>

      <ExchangeRules />

      <footer class="page-footer">
        <p class="page-footer__sig">Nankai Secondary School International Department · Gift Exchange</p>
      </footer>
    </div>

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
import { ArrowRight, ChevronDown, Gift, Search, Sparkles } from 'lucide-vue-next'
import { api, ApiError, type PublicStatus } from '../api/client'
import cornerBottomRight from '../assets/corner-bottom-right.webp'
import cornerTopLeft from '../assets/corner-top-left.webp'
import sideLeftOrnament from '../assets/side-left-ornament.webp'
import sideRightOrnament from '../assets/side-right-ornament.webp'
import ExchangeProcess from '../components/ExchangeProcess.vue'
import ExchangeRules from '../components/ExchangeRules.vue'
import FestiveBackdrop from '../components/FestiveBackdrop.vue'
import NicknameCloud from '../components/NicknameCloud.vue'
import QueryModal from '../components/QueryModal.vue'
import SnowfallCanvas from '../components/SnowfallCanvas.vue'
import SubmitModal from '../components/SubmitModal.vue'
import { formatDateTimeCn, formatHeroDate } from '../utils/time'

const status = ref<PublicStatus | null>(null)
const loadError = ref('')

const submitModalOpen = ref(false)
const queryModalOpen = ref(false)
const resubmitEmail = ref('')

const modalsOpen = computed(() => submitModalOpen.value || queryModalOpen.value)

const approvedNicknames = computed(() => status.value?.approved_nicknames ?? [])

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

function scrollToContent() {
  const target = document.getElementById('community')
  if (target) {
    target.scrollIntoView({ behavior: 'smooth', block: 'start' })
  }
}

onMounted(() => {
  fetchStatus()
})
</script>

<style scoped>
.home-page {
  position: relative;
  min-height: 100dvh;
  overflow-x: hidden;
}

/* Full-viewport first fold */
.hero-screen {
  position: relative;
  z-index: 2;
  min-height: 100dvh;
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: clamp(32px, 6vh, 64px) clamp(20px, 5vw, 48px) clamp(84px, 11vh, 112px);
}

.hero-corner {
  position: absolute;
  height: auto;
  user-select: none;
  -webkit-user-drag: none;
  pointer-events: none;
  z-index: 1;
  filter: drop-shadow(0 12px 26px rgba(26, 2, 5, 0.42));
}

.hero-corner--top-left {
  top: 0;
  left: 0;
  width: clamp(190px, 27vw, 410px);
}

/* Extended bottom-right pine bough: top 71.8% sits inside the hero identically to before,
   while the lower 28.2% cascades organically across the fold without a straight cutoff. */
.hero-corner--bottom-right {
  right: 0;
  bottom: 0;
  width: clamp(195px, 28vw, 430px);
  transform: translateY(28.2%);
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

/* Exaggerated two-line brush calligraphy title */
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

/* Permanent, prominent reveal-time display */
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
  margin: 0 0 clamp(24px, 4vh, 36px);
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

/* CTA Zone: side-by-side dual pill layout */
.cta-zone {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 14px;
  width: 100%;
}

.cta-row {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  gap: 14px;
}

.hero-cta {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  height: 54px;
  padding: 0 30px;
  border-radius: 999px;
  border: 1px solid rgba(255, 236, 179, 0.72);
  background: linear-gradient(180deg, #fffdf7 0%, #f9ebd2 100%);
  color: #7e0b14;
  font-size: 15.5px;
  font-weight: 700;
  letter-spacing: 0.06em;
  white-space: nowrap;
  box-shadow:
    0 14px 34px rgba(28, 2, 5, 0.44),
    0 0 0 1px rgba(255, 255, 255, 0.45) inset;
  transition: transform 0.2s ease, box-shadow 0.2s ease, filter 0.2s ease;
}

.hero-cta--gold-pill {
  border-color: rgba(255, 242, 198, 0.78);
  background: linear-gradient(180deg, #f3cd6c 0%, #dda941 100%);
  color: #36080d;
  box-shadow:
    0 14px 34px rgba(28, 2, 5, 0.46),
    0 0 24px rgba(244, 198, 87, 0.26),
    inset 0 1px 0 rgba(255, 248, 224, 0.65);
}

.hero-cta:hover {
  transform: translateY(-2px);
  box-shadow:
    0 18px 40px rgba(28, 2, 5, 0.52),
    0 0 28px rgba(255, 224, 130, 0.36);
}

.hero-cta:hover .hero-cta__arrow {
  transform: translateX(3px);
}

.hero-cta__arrow {
  transition: transform 0.2s ease;
}

.hero-cta:active {
  transform: translateY(0);
}

.hero-cta-secondary {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  height: 54px;
  padding: 0 28px;
  border-radius: 999px;
  border: 1px solid rgba(255, 228, 174, 0.42);
  background: rgba(34, 4, 8, 0.44);
  backdrop-filter: blur(8px);
  color: #fff7ea;
  font-size: 15.5px;
  font-weight: 600;
  letter-spacing: 0.06em;
  white-space: nowrap;
  box-shadow: 0 12px 28px rgba(24, 2, 5, 0.34);
  transition:
    transform 0.2s ease,
    border-color 0.2s ease,
    background-color 0.2s ease,
    box-shadow 0.2s ease;
}

.hero-cta-secondary:hover {
  transform: translateY(-2px);
  border-color: rgba(255, 232, 175, 0.8);
  background: rgba(54, 6, 12, 0.62);
  box-shadow:
    0 16px 34px rgba(24, 2, 5, 0.42),
    0 0 20px rgba(255, 220, 140, 0.16);
}

.hero-cta-secondary:active {
  transform: translateY(0);
}

.deadline-caption {
  margin: 2px 0 0;
  font-size: 13px;
  letter-spacing: 0.05em;
  color: rgba(255, 232, 204, 0.72);
}

/* Bottom center scroll prompt */
.scroll-cue {
  position: absolute;
  left: 50%;
  bottom: clamp(16px, 2.8vh, 28px);
  transform: translateX(-50%);
  z-index: 4;
  border: none;
  background: transparent;
  padding: 8px 16px;
  display: inline-flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  color: rgba(255, 234, 188, 0.78);
  transition: color 0.2s ease;
}

.scroll-cue:hover {
  color: #fff4d2;
}

.scroll-cue__label {
  font-size: 11px;
  letter-spacing: 0.24em;
  text-indent: 0.24em;
  text-transform: uppercase;
}

.scroll-cue__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  animation: scroll-cue-float 2.2s ease-in-out infinite;
}

@keyframes scroll-cue-float {
  0%,
  100% {
    transform: translateY(0);
    opacity: 0.72;
  }
  50% {
    transform: translateY(6px);
    opacity: 1;
  }
}

/* Below-the-fold flow */
.content-flow {
  position: relative;
  z-index: 2;
  background:
    radial-gradient(ellipse 75% 420px at 50% 18%, rgba(162, 18, 28, 0.24) 0%, transparent 72%),
    radial-gradient(ellipse 68% 420px at 50% 56%, rgba(146, 15, 24, 0.22) 0%, transparent 72%),
    radial-gradient(ellipse 75% 460px at 50% 88%, rgba(124, 12, 20, 0.2) 0%, transparent 72%);
}

.side-ornament {
  position: absolute;
  height: auto;
  z-index: 1;
  pointer-events: none;
  user-select: none;
  -webkit-user-drag: none;
  filter: drop-shadow(0 14px 28px rgba(18, 1, 4, 0.48));
}

.side-ornament--left {
  left: 0;
  top: 29%;
  width: clamp(165px, 20vw, 295px);
  transform: translateX(-14%);
}

.side-ornament--right {
  right: 0;
  top: 63%;
  width: clamp(165px, 20vw, 295px);
  transform: translateX(14%);
}

.section-divider {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 14px;
  max-width: 520px;
  margin: 0 auto;
  padding: 0 24px;
}

.section-divider__line {
  flex: 1;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(246, 206, 114, 0.34), transparent);
}

.section-divider__diamond {
  width: 6px;
  height: 6px;
  transform: rotate(45deg);
  border: 1px solid rgba(251, 214, 122, 0.65);
  background: rgba(251, 214, 122, 0.22);
}

.page-footer {
  text-align: center;
  padding: 12px 24px clamp(40px, 6vh, 56px);
}

.page-footer__sig {
  margin: 0;
  font-size: 12px;
  letter-spacing: 0.16em;
  color: rgba(248, 224, 186, 0.42);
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

@media (max-width: 1280px) and (min-width: 641px) {
  .side-ornament--left {
    width: clamp(150px, 19vw, 240px);
    transform: translateX(-28%);
    opacity: 0.86;
  }

  .side-ornament--right {
    width: clamp(150px, 19vw, 240px);
    transform: translateX(28%);
    opacity: 0.86;
  }
}

/* Tablet portrait */
@media (max-width: 1024px) and (orientation: portrait) {
  .hero-corner--top-left {
    width: clamp(190px, 34vw, 320px);
  }
  .hero-corner--bottom-right {
    width: clamp(200px, 36vw, 335px);
  }
}

/* Mobile portrait */
@media (max-width: 640px) {
  .hero-screen {
    padding-top: max(74px, env(safe-area-inset-top));
    padding-bottom: max(92px, env(safe-area-inset-bottom));
  }

  .hero-corner--top-left {
    width: clamp(148px, 42vw, 200px);
    top: -6px;
    left: -6px;
    opacity: 0.94;
  }

  .hero-corner--bottom-right {
    width: clamp(156px, 44vw, 210px);
    right: -6px;
    bottom: -6px;
    transform: translateY(28.2%);
    opacity: 0.94;
  }

  .side-ornament--left {
    width: clamp(104px, 29vw, 148px);
    top: 24.5%;
    transform: translateX(-38%);
    opacity: 0.78;
  }

  .side-ornament--right {
    width: clamp(104px, 29vw, 148px);
    top: 53.5%;
    transform: translateX(38%);
    opacity: 0.78;
  }

  .cta-row {
    gap: 10px;
  }

  .hero-cta,
  .hero-cta-secondary {
    height: 48px;
    padding: 0 20px;
    font-size: 14.5px;
  }
}

/* Short landscape viewports */
@media (max-height: 540px) {
  .hero-corner--top-left {
    width: clamp(120px, 22vh, 210px);
  }
  .hero-corner--bottom-right {
    width: clamp(125px, 24vh, 220px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .scroll-cue__icon {
    animation: none;
  }
}
</style>
