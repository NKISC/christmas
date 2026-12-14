<template>
  <section id="rules" class="editorial-section rules-section" aria-labelledby="rules-heading">
    <div class="section-inner">
      <header class="section-header">
        <div class="section-eyebrow">
          <span class="eyebrow-line" />
          <span>KEEP CHRISTMAS MERRY &amp; FAIR</span>
          <span class="eyebrow-line" />
        </div>
        <h2 id="rules-heading" class="section-title">
          A few little <em class="section-title__accent">rules</em>
        </h2>
        <p class="section-subtitle">认真挑选，快乐交换，让每个人都收获一份合适的惊喜。</p>
      </header>

      <div class="rules-folio">
        <article
          v-for="rule in rules"
          :key="rule.num"
          class="rule-cell"
        >
          <div class="rule-cell__top">
            <span class="rule-num">{{ rule.num }}</span>
            <div class="rule-headings">
              <h3 class="rule-title-en">{{ rule.titleEn }}</h3>
              <p class="rule-title-cn">{{ rule.titleCn }}</p>
            </div>
          </div>

          <p class="rule-body-cn">{{ rule.bodyCn }}</p>
        </article>

        <article class="rule-cell rule-cell--wide">
          <div class="rule-cell__top">
            <span class="rule-num">05</span>
            <div class="rule-headings">
              <h3 class="rule-title-en">From Our Team</h3>
              <p class="rule-title-cn">小编的话</p>
            </div>
          </div>

          <div class="team-note">
            <p class="rule-body-cn">
              本来是一个觉得非常有意思的想法，结果发现落实的时候真的好麻烦qwq。最后这个活动能以这样的形式跟大家见面是我们整个小团队共同的努力💪。可能中间报名过程有点麻烦，不过希望大家还是能踊跃参与！🥹
            </p>
            <p class="rule-body-cn">
              至于为什么选择通过邮箱呢？是为了帮助大家提前适应，多查看邮箱嘻嘻～😁
            </p>
            <p class="rule-body-cn">
              最后，因为这的确是一个很值得进行下去的事情，如果大家谁有意向接任的话，欢迎通过
              <a class="team-note__email" href="mailto:christmas.nkisc@outlook.com">christmas.nkisc@outlook.com</a>
              联系我们！💗
            </p>
            <p class="team-note__sig">———— Secret Santas</p>
          </div>
        </article>
      </div>
    </div>
  </section>
</template>

<script setup lang="ts">
const rules = [
  {
    num: '01',
    titleEn: 'Who Can Join & Gifts',
    titleCn: '参与对象与礼物要求',
    bodyCn:
      '南开中学国际部在校师生均可参加。礼物价格不得超过100元，应安全、适宜、适合随机交换，请认真挑选。',
  },
  {
    num: '02',
    titleEn: 'Registration',
    titleCn: '报名方式',
    bodyCn: '请于12月23日24:00前验证邮箱，提交个人昵称和礼物描述，也可以附上礼物图片。',
  },
  {
    num: '03',
    titleEn: 'Thoughtful Review',
    titleCn: '礼物审核',
    bodyCn: 'Secret Santas 将审核礼物。邮箱、礼物内容及审核信息将被保密，昵称经本人同意后公开展示。',
  },
  {
    num: '04',
    titleEn: 'The Exchange',
    titleCn: '活动流程',
    bodyCn: '请于12月25日13:00到达公能楼A205。抽签开放后，每位参与者随机获得一个昵称并亲手赠送礼物。',
  },
]
</script>

<style scoped>
.rules-section {
  position: relative;
  z-index: 2;
  padding: clamp(56px, 8.5vh, 96px) clamp(20px, 5vw, 48px) clamp(76px, 11vh, 128px);
}

.section-inner {
  width: 100%;
  max-width: 1020px;
  margin: 0 auto;
}

.section-header {
  text-align: center;
  max-width: 620px;
  margin: 0 auto clamp(36px, 5.5vh, 56px);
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
  text-wrap: balance;
}

/* Unified fine-lined invitation folio (2-column architectural grid, hairlines instead of 6 separate white SaaS cards) */
.rules-folio {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  border-top: 1px solid rgba(246, 206, 114, 0.34);
  border-bottom: 1px solid rgba(246, 206, 114, 0.34);
  background: rgba(34, 3, 7, 0.44);
  backdrop-filter: blur(6px);
  box-shadow: 0 24px 64px rgba(18, 1, 4, 0.34);
}

.rule-cell {
  position: relative;
  padding: clamp(24px, 3.4vw, 34px) clamp(20px, 3.4vw, 36px);
  border-bottom: 1px solid rgba(246, 206, 114, 0.16);
  transition: background-color 0.25s ease;
}

.rule-cell:hover {
  background-color: rgba(255, 224, 150, 0.035);
}

.rule-cell:not(.rule-cell--wide):nth-child(odd) {
  border-right: 1px solid rgba(246, 206, 114, 0.16);
}

.rule-cell--wide {
  grid-column: 1 / -1;
  border-right: none;
  border-bottom: none;
}

.rule-cell__top {
  display: flex;
  align-items: baseline;
  gap: 14px;
  margin-bottom: 14px;
}

.rule-num {
  font-family: var(--font-serif);
  font-style: italic;
  font-size: clamp(1.35rem, 2.3vw, 1.65rem);
  font-weight: 600;
  line-height: 1;
  color: #f5c963;
  flex-shrink: 0;
  min-width: 1.75em;
}

.rule-headings {
  min-width: 0;
}

.rule-title-en {
  margin: 0 0 3px;
  font-family: var(--font-serif);
  font-size: clamp(1.12rem, 1.9vw, 1.32rem);
  font-weight: 700;
  color: #fffaf0;
  letter-spacing: 0.01em;
}

.rule-title-cn {
  margin: 0;
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.12em;
  color: rgba(247, 205, 110, 0.86);
}

.rule-body-cn {
  margin: 0;
  font-size: 14.5px;
  line-height: 1.8;
  color: rgba(255, 248, 236, 0.94);
}

.team-note {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.team-note__email {
  color: #f7cd6e;
  text-decoration: underline;
  text-underline-offset: 3px;
  text-decoration-color: rgba(247, 205, 110, 0.5);
  transition: color 0.18s ease, text-decoration-color 0.18s ease;
}

.team-note__email:hover {
  color: #fff2be;
  text-decoration-color: #fff2be;
}

.team-note__sig {
  margin: 6px 0 0;
  text-align: right;
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.06em;
  color: #f5c963;
}

@media (max-width: 760px) {
  .rules-folio {
    grid-template-columns: 1fr;
  }

  .rule-cell:not(.rule-cell--wide):nth-child(odd) {
    border-right: none;
  }

  .rule-cell {
    border-bottom: 1px solid rgba(246, 206, 114, 0.16);
  }

  .rule-cell:last-child {
    border-bottom: none;
  }
}
</style>
