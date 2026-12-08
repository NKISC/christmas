<template>
  <section id="process" class="editorial-section process-section" aria-labelledby="process-heading">
    <div class="section-inner">
      <header class="section-header">
        <div class="section-eyebrow">
          <span class="eyebrow-line" />
          <span>A LITTLE CHRISTMAS CHOREOGRAPHY</span>
          <span class="eyebrow-line" />
        </div>
        <h2 id="process-heading" class="section-title">
          How the magic <em class="section-title__accent">works</em>
        </h2>
        <p class="section-subtitle">四步完成一次充满仪式感的礼物交换。</p>
      </header>

      <ol class="choreography-track">
        <li v-for="step in steps" :key="step.num" class="choreography-step">
          <span class="step-num">{{ step.num }}</span>

          <div class="step-medallion-wrap" aria-hidden="true">
            <span class="step-medallion">
              <component :is="step.icon" :size="20" :stroke-width="1.65" />
            </span>
          </div>

          <div class="step-body">
            <h3 class="step-title-en">{{ step.titleEn }}</h3>
            <p class="step-title-cn">{{ step.titleCn }}</p>
            <p class="step-desc">{{ step.desc }}</p>
          </div>
        </li>
      </ol>
    </div>
  </section>
</template>

<script setup lang="ts">
import { BadgeCheck, Gift, HeartHandshake, Sparkles } from 'lucide-vue-next'

const steps = [
  {
    num: '01',
    icon: Gift,
    titleEn: 'Submit Your Gift',
    titleCn: '提交礼物',
    desc: '验证邮箱，留下昵称与礼物描述。',
  },
  {
    num: '02',
    icon: BadgeCheck,
    titleEn: 'Get Approved',
    titleCn: '等待审核',
    desc: '小编确认礼物安全、适宜且有心意。',
  },
  {
    num: '03',
    icon: Sparkles,
    titleEn: 'Draw Your Match',
    titleCn: '随机抽签',
    desc: '到场后开启礼物盒，揭晓神秘昵称。',
  },
  {
    num: '04',
    icon: HeartHandshake,
    titleEn: 'Exchange Gifts',
    titleCn: '交换礼物',
    desc: '找到对方，亲手交换一份圣诞惊喜。',
  },
]
</script>

<style scoped>
.process-section {
  position: relative;
  z-index: 2;
  padding: clamp(56px, 8.5vh, 96px) clamp(20px, 5vw, 48px);
}

.section-inner {
  width: 100%;
  max-width: 1020px;
  margin: 0 auto;
}

.section-header {
  text-align: center;
  max-width: 620px;
  margin: 0 auto clamp(42px, 6.5vh, 66px);
}

.section-eyebrow {
  display: inline-flex;
  align-items: center;
  gap: 14px;
  font-size: 11.5px;
  font-weight: 600;
  letter-spacing: 0.26em;
  text-indent: 0.26em;
  color: rgba(248, 223, 163, 0.88);
  margin-bottom: 14px;
}

.eyebrow-line {
  width: clamp(18px, 4vw, 38px);
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(248, 223, 163, 0.65), transparent);
}

.section-title {
  margin: 0 0 12px;
  font-family: var(--font-serif);
  font-size: clamp(2rem, 4.8vw, 3.15rem);
  font-weight: 700;
  line-height: 1.15;
  color: #fffaf0;
  text-shadow: 0 4px 22px rgba(28, 2, 5, 0.45);
}

.section-title__accent {
  font-style: italic;
  font-weight: 600;
  background: linear-gradient(180deg, #fff5c4 0%, #f6ca5c 62%, #dfa12d 100%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
}

.section-subtitle {
  margin: 0;
  font-size: clamp(14.5px, 1.9vw, 16px);
  line-height: 1.7;
  color: rgba(255, 240, 218, 0.78);
}

/* Open editorial timeline — continuous golden thread connecting 4 medallions */
.choreography-track {
  position: relative;
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: clamp(20px, 3vw, 36px);
}

.choreography-track::before {
  content: '';
  position: absolute;
  top: 56px;
  left: 8%;
  right: 8%;
  height: 1px;
  background: linear-gradient(
    90deg,
    transparent 0%,
    rgba(246, 206, 114, 0.52) 12%,
    rgba(246, 206, 114, 0.52) 88%,
    transparent 100%
  );
  pointer-events: none;
}

.choreography-step {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  text-align: center;
  padding: 0 6px;
}

.step-num {
  font-family: var(--font-serif);
  font-size: 13px;
  letter-spacing: 0.22em;
  text-indent: 0.22em;
  color: rgba(251, 214, 122, 0.85);
  margin-bottom: 12px;
}

.step-medallion-wrap {
  position: relative;
  z-index: 1;
  margin-bottom: 22px;
}

.step-medallion {
  width: 54px;
  height: 54px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #ffe394;
  background: radial-gradient(circle at 35% 30%, #7f0d16 0%, #3d050a 100%);
  border: 1px solid rgba(251, 214, 122, 0.56);
  box-shadow:
    0 0 0 5px rgba(58, 6, 11, 0.72),
    0 10px 24px rgba(18, 1, 4, 0.42),
    inset 0 0 14px rgba(255, 224, 130, 0.14);
  transition: transform 0.26s ease, border-color 0.26s ease, box-shadow 0.26s ease;
}

.choreography-step:hover .step-medallion {
  transform: translateY(-3px);
  border-color: rgba(255, 232, 165, 0.92);
  box-shadow:
    0 0 0 5px rgba(74, 8, 14, 0.78),
    0 14px 30px rgba(18, 1, 4, 0.5),
    0 0 22px rgba(255, 220, 125, 0.28);
}

.step-body {
  display: flex;
  flex-direction: column;
  align-items: center;
}

.step-title-en {
  margin: 0 0 6px;
  font-family: var(--font-serif);
  font-size: clamp(1.1rem, 1.8vw, 1.28rem);
  font-weight: 700;
  color: #fffaf0;
  letter-spacing: 0.01em;
}

.step-title-cn {
  margin: 0 0 10px;
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-indent: 0.14em;
  color: #f7cd6e;
}

.step-desc {
  margin: 0;
  max-width: 240px;
  font-size: 13.5px;
  line-height: 1.72;
  color: rgba(255, 240, 220, 0.76);
  text-wrap: balance;
}

/* Tablet: 2x2 clean grid without broken horizontal line */
@media (max-width: 900px) and (min-width: 641px) {
  .choreography-track {
    grid-template-columns: repeat(2, 1fr);
    gap: 36px 28px;
  }

  .choreography-track::before {
    display: none;
  }
}

/* Mobile: refined vertical golden thread timeline */
@media (max-width: 640px) {
  .choreography-track {
    grid-template-columns: 1fr;
    gap: 28px;
    max-width: 440px;
    margin: 0 auto;
  }

  .choreography-track::before {
    top: 24px;
    bottom: 24px;
    left: 25px;
    right: auto;
    width: 1px;
    height: auto;
    background: linear-gradient(
      180deg,
      rgba(246, 206, 114, 0.2) 0%,
      rgba(246, 206, 114, 0.58) 18%,
      rgba(246, 206, 114, 0.58) 82%,
      rgba(246, 206, 114, 0.2) 100%
    );
  }

  .choreography-step {
    display: grid;
    grid-template-columns: 52px 1fr;
    align-items: start;
    text-align: left;
    column-gap: 18px;
    padding: 0;
  }

  .step-num {
    grid-column: 2;
    grid-row: 1;
    margin-bottom: 4px;
    text-indent: 0;
  }

  .step-medallion-wrap {
    grid-column: 1;
    grid-row: 1 / span 2;
    margin-bottom: 0;
    margin-top: 2px;
  }

  .step-medallion {
    width: 50px;
    height: 50px;
  }

  .step-body {
    grid-column: 2;
    grid-row: 2;
    align-items: flex-start;
  }

  .step-title-cn {
    text-indent: 0;
  }

  .step-desc {
    max-width: none;
  }
}
</style>
