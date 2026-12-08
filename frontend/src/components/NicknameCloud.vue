<template>
  <section id="community" class="editorial-section community-section" aria-labelledby="community-heading">
    <div class="section-inner">
      <header class="section-header">
        <div class="section-eyebrow">
          <span class="eyebrow-line" />
          <span>OUR FESTIVE COMMUNITY</span>
          <span class="eyebrow-line" />
        </div>
        <h2 id="community-heading" class="section-title">
          Good company. <em class="section-title__accent">Great surprises.</em>
        </h2>
        <p class="section-subtitle">
          A little gift, a new connection, and one very merry Christmas across our international school community.
        </p>
      </header>

      <div class="cloud-vessel">
        <!-- Corner gold hairline ornaments -->
        <span class="corner-tick corner-tick--tl" aria-hidden="true" />
        <span class="corner-tick corner-tick--tr" aria-hidden="true" />
        <span class="corner-tick corner-tick--bl" aria-hidden="true" />
        <span class="corner-tick corner-tick--br" aria-hidden="true" />

        <div class="cloud-vessel__meta">
          <span class="cloud-meta__label">THE NICE LIST · 圣诞伙伴</span>
          <span class="cloud-meta__count">
            <strong>{{ approvedCount }}</strong> 位已加入
          </span>
        </div>

        <div
          v-if="cloudItems.length > 0"
          class="word-cloud"
          :class="{
            'word-cloud--sparse': cloudItems.length <= 6,
            'word-cloud--dense': cloudItems.length >= 24,
          }"
          role="list"
          aria-label="已参与活动的昵称词云"
        >
          <span
            v-for="item in cloudItems"
            :key="item.key"
            role="listitem"
            class="cloud-word"
            :class="[`cloud-word--tier-${item.tier}`, `cloud-word--tone-${item.tone}`, { 'cloud-word--serif': item.serif }]"
            :style="{
              transform: `rotate(${item.rotate}deg) translateY(${item.shiftY}px)`,
              animationDelay: `${item.delay}s`,
            }"
          >
            {{ item.name }}
          </span>
        </div>

        <div v-else class="cloud-empty">
          <div class="cloud-empty__ornament" aria-hidden="true">
            <Sparkles :size="20" :stroke-width="1.5" />
          </div>
          <p class="cloud-empty__title">The first stockings are still being hung.</p>
          <p class="cloud-empty__copy">已审核通过的参与者昵称会在这里汇聚成一片星光词云。</p>
        </div>

        <div class="cloud-vessel__footer">
          <ShieldCheck :size="14" :stroke-width="1.75" />
          <span>仅展示已通过审核的参与者昵称 · 邮箱与礼物信息始终保密</span>
        </div>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ShieldCheck, Sparkles } from 'lucide-vue-next'

const props = defineProps<{
  nicknames: string[]
  approvedCount: number
}>()

interface CloudWord {
  key: string
  name: string
  tier: 1 | 2 | 3 | 4
  tone: 'gold' | 'ivory' | 'champagne' | 'blush'
  serif: boolean
  rotate: number
  shiftY: number
  delay: number
}

function hashString(input: string): number {
  let h = 2166136261
  for (let i = 0; i < input.length; i += 1) {
    h ^= input.charCodeAt(i)
    h = Math.imul(h, 16777619)
  }
  return h >>> 0
}

/**
 * Arranges words in an organic center-weighted cloud order:
 * prominent tiers cluster gently near the middle while lighter tiers orbit around them.
 */
const cloudItems = computed<CloudWord[]>(() => {
  const cleaned = props.nicknames.map((n) => n.trim()).filter(Boolean)
  if (cleaned.length === 0) return []

  const tones: CloudWord['tone'][] = ['gold', 'ivory', 'champagne', 'blush']

  const raw: CloudWord[] = cleaned.map((name, idx) => {
    const h = hashString(`${name}#${idx}`)
    const tierRoll = h % 100
    let tier: 1 | 2 | 3 | 4
    if (cleaned.length <= 5) {
      tier = (idx % 2 === 0 ? 4 : 3) as 3 | 4
    } else if (tierRoll < 16) {
      tier = 4
    } else if (tierRoll < 44) {
      tier = 3
    } else if (tierRoll < 78) {
      tier = 2
    } else {
      tier = 1
    }

    const tone = tones[(h >>> 4) % tones.length]
    const serif = ((h >>> 8) % 10) < 6
    const angleBucket = ((h >>> 12) % 7) - 3 // -3..+3 deg
    const rotate = angleBucket * 1.1
    const shiftY = (((h >>> 16) % 9) - 4) * 1.5
    const delay = ((h >>> 20) % 24) * 0.12

    return {
      key: `${idx}-${name}`,
      name,
      tier,
      tone,
      serif,
      rotate,
      shiftY,
      delay,
    }
  })

  // Sort by prominence descending, then alternate placement left/right from the center
  // so larger words naturally anchor the heart of the cloud.
  const sorted = [...raw].sort((a, b) => b.tier - a.tier)
  const arranged: CloudWord[] = []
  for (let i = 0; i < sorted.length; i += 1) {
    if (i % 2 === 0) {
      arranged.push(sorted[i])
    } else {
      arranged.unshift(sorted[i])
    }
  }
  return arranged
})
</script>

<style scoped>
.community-section {
  position: relative;
  z-index: 2;
  padding: clamp(64px, 10vh, 112px) clamp(20px, 5vw, 48px) clamp(48px, 7vh, 80px);
}

.section-inner {
  width: 100%;
  max-width: 960px;
  margin: 0 auto;
}

.section-header {
  text-align: center;
  max-width: 660px;
  margin: 0 auto clamp(34px, 5vh, 52px);
}

.section-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.28em;
  text-indent: 0.28em;
  color: rgba(248, 223, 163, 0.88);
  margin-bottom: 14px;
}

.eyebrow-line {
  width: clamp(20px, 4vw, 40px);
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(248, 223, 163, 0.65), transparent);
}

.section-title {
  margin: 0 0 14px;
  font-family: var(--font-serif);
  font-size: clamp(2rem, 4.8vw, 3.15rem);
  font-weight: 700;
  line-height: 1.15;
  letter-spacing: 0.01em;
  color: #fffaf0;
  text-shadow: 0 4px 22px rgba(28, 2, 5, 0.45);
}

.section-title__accent {
  font-style: italic;
  font-weight: 600;
  white-space: nowrap;
  background: linear-gradient(180deg, #fff5c4 0%, #f6ca5c 62%, #dfa12d 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.section-subtitle {
  margin: 0;
  font-size: clamp(14px, 1.9vw, 15.5px);
  line-height: 1.75;
  color: rgba(255, 240, 218, 0.76);
  text-wrap: balance;
}

/* Velvet embossed guestbook vessel — no white SaaS card */
.cloud-vessel {
  position: relative;
  border-radius: 4px;
  background:
    radial-gradient(ellipse 70% 60% at 50% 45%, rgba(164, 22, 34, 0.26) 0%, rgba(42, 4, 9, 0.56) 100%);
  border: 1px solid rgba(246, 206, 114, 0.24);
  box-shadow:
    0 24px 64px rgba(18, 1, 4, 0.36),
    inset 0 0 0 1px rgba(255, 240, 206, 0.06);
  padding: clamp(22px, 3.6vw, 34px) clamp(20px, 4vw, 44px);
  backdrop-filter: blur(6px);
}

.corner-tick {
  position: absolute;
  width: 14px;
  height: 14px;
  pointer-events: none;
  border-color: rgba(251, 214, 122, 0.65);
  border-style: solid;
  border-width: 0;
}

.corner-tick--tl {
  top: 7px;
  left: 7px;
  border-top-width: 1px;
  border-left-width: 1px;
}

.corner-tick--tr {
  top: 7px;
  right: 7px;
  border-top-width: 1px;
  border-right-width: 1px;
}

.corner-tick--bl {
  bottom: 7px;
  left: 7px;
  border-bottom-width: 1px;
  border-left-width: 1px;
}

.corner-tick--br {
  bottom: 7px;
  right: 7px;
  border-bottom-width: 1px;
  border-right-width: 1px;
}

.cloud-vessel__meta {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
  padding-bottom: 16px;
  border-bottom: 1px solid rgba(246, 206, 114, 0.16);
}

.cloud-meta__label {
  font-size: 12px;
  letter-spacing: 0.18em;
  color: rgba(248, 223, 163, 0.78);
  font-weight: 500;
}

.cloud-meta__count {
  font-size: 13px;
  color: rgba(255, 240, 218, 0.78);
  letter-spacing: 0.04em;
}

.cloud-meta__count strong {
  font-family: var(--font-serif);
  font-size: 1.35em;
  color: #ffe38f;
  margin-right: 2px;
}

/* Word Cloud Stage */
.word-cloud {
  max-width: 760px;
  margin: 0 auto;
  min-height: clamp(200px, 29vh, 285px);
  padding: clamp(30px, 4.8vh, 48px) clamp(8px, 2vw, 20px);
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: center;
  align-content: center;
  gap: 14px 26px;
}

.word-cloud--sparse {
  gap: 18px 34px;
}

.word-cloud--dense {
  gap: 12px 22px;
}

.word-cloud:hover .cloud-word {
  opacity: 0.45;
}

.word-cloud .cloud-word:hover {
  opacity: 1;
  color: #fff8db;
  text-shadow:
    0 0 18px rgba(255, 224, 132, 0.65),
    0 2px 12px rgba(28, 2, 5, 0.6);
  z-index: 2;
}

.cloud-word {
  position: relative;
  display: inline-block;
  line-height: 1.24;
  padding: 2px 6px;
  user-select: text;
  transition: opacity 0.28s ease, color 0.24s ease, text-shadow 0.24s ease, filter 0.24s ease;
  cursor: default;
  max-width: 100%;
  word-break: break-word;
}

.cloud-word--serif {
  font-family: var(--font-serif);
}

.cloud-word--tier-4 {
  font-size: clamp(1.62rem, 3.4vw, 2.3rem);
  font-weight: 700;
  letter-spacing: 0.04em;
}

.cloud-word--tier-3 {
  font-size: clamp(1.22rem, 2.3vw, 1.6rem);
  font-weight: 600;
  letter-spacing: 0.03em;
}

.cloud-word--tier-2 {
  font-size: clamp(0.98rem, 1.65vw, 1.18rem);
  font-weight: 500;
  letter-spacing: 0.02em;
}

.cloud-word--tier-1 {
  font-size: clamp(0.84rem, 1.25vw, 0.96rem);
  font-weight: 400;
  letter-spacing: 0.02em;
  opacity: 0.8;
}

.cloud-word--tone-gold {
  color: #ffe28c;
  text-shadow: 0 2px 16px rgba(246, 200, 88, 0.22);
}

.cloud-word--tone-ivory {
  color: #fff9ef;
  text-shadow: 0 2px 12px rgba(24, 2, 5, 0.42);
}

.cloud-word--tone-champagne {
  color: #f4d6a0;
}

.cloud-word--tone-blush {
  color: rgba(255, 224, 212, 0.86);
}

/* Poetic Empty State */
.cloud-empty {
  min-height: 196px;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 28px 16px;
}

.cloud-empty__ornament {
  width: 46px;
  height: 46px;
  border-radius: 999px;
  border: 1px solid rgba(248, 223, 163, 0.35);
  background: radial-gradient(circle, rgba(255, 224, 130, 0.14) 0%, transparent 72%);
  color: #ffe394;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
}

.cloud-empty__title {
  margin: 0 0 6px;
  font-family: var(--font-serif);
  font-size: clamp(1.08rem, 2.2vw, 1.28rem);
  font-style: italic;
  color: #fff5e0;
}

.cloud-empty__copy {
  margin: 0;
  font-size: 13.5px;
  color: rgba(255, 236, 210, 0.68);
}

.cloud-vessel__footer {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  padding-top: 16px;
  border-top: 1px solid rgba(246, 206, 114, 0.14);
  font-size: 12.5px;
  color: rgba(248, 224, 186, 0.64);
  text-align: center;
}

.cloud-vessel__footer svg {
  color: rgba(246, 206, 114, 0.72);
  flex-shrink: 0;
}

@media (max-width: 640px) {
  .cloud-vessel__meta {
    flex-direction: column;
    align-items: center;
    text-align: center;
    gap: 6px;
  }

  .word-cloud {
    gap: 10px 16px;
    padding: 24px 6px;
  }
}
</style>
