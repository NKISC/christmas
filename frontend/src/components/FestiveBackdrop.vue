<template>
  <div
    class="festive-backdrop"
    :class="{ 'festive-backdrop--paused': paused }"
    aria-hidden="true"
  >
    <div class="crimson-glow"></div>

    <!-- Subtle golden stardust & warm bokeh inspired by classic Christmas greeting cards -->
    <div class="sparkles-layer">
      <span
        v-for="dot in sparkles"
        :key="dot.id"
        class="sparkle"
        :class="[dot.kind, { 'dot--soft': dot.kind === 'dot' && dot.opacity < 0.56 }]"
        :style="{
          left: `${dot.x}%`,
          top: `${dot.y}%`,
          width: `${dot.size}px`,
          height: `${dot.size}px`,
          opacity: dot.opacity,
          animationDelay: `${dot.delay}s`,
          animationDuration: `${dot.duration}s`,
        }"
      />
    </div>

    <!-- Corner botanical ornaments -->
    <template v-if="showCorners">
      <img
        :src="cornerTopLeft"
        alt=""
        class="corner-art corner-art--top-left"
        draggable="false"
      />
      <img
        :src="cornerBottomRight"
        alt=""
        class="corner-art corner-art--bottom-right"
        draggable="false"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import cornerTopLeft from '../assets/corner-top-left.webp'
import cornerBottomRight from '../assets/corner-bottom-right.webp'

withDefaults(
  defineProps<{
    paused?: boolean
    showCorners?: boolean
  }>(),
  {
    paused: false,
    showCorners: true,
  },
)

interface SparkleDot {
  id: number
  x: number
  y: number
  size: number
  opacity: number
  delay: number
  duration: number
  kind: 'dot' | 'bokeh' | 'star'
}

// Deterministic, balanced distribution leaving the center calm and airy
const sparkles: SparkleDot[] = [
  { id: 1, x: 16, y: 22, size: 3, opacity: 0.72, delay: 0.2, duration: 4.2, kind: 'dot' },
  { id: 2, x: 24, y: 12, size: 2.5, opacity: 0.65, delay: 1.4, duration: 5.1, kind: 'dot' },
  { id: 3, x: 34, y: 18, size: 14, opacity: 0.14, delay: 0.8, duration: 7.4, kind: 'bokeh' },
  { id: 4, x: 46, y: 9, size: 3, opacity: 0.55, delay: 2.1, duration: 4.8, kind: 'dot' },
  { id: 5, x: 64, y: 11, size: 2.5, opacity: 0.68, delay: 0.5, duration: 5.5, kind: 'dot' },
  { id: 6, x: 76, y: 18, size: 4, opacity: 0.78, delay: 1.9, duration: 3.9, kind: 'star' },
  { id: 7, x: 86, y: 14, size: 18, opacity: 0.12, delay: 2.8, duration: 8.2, kind: 'bokeh' },
  { id: 8, x: 91, y: 28, size: 3, opacity: 0.62, delay: 1.1, duration: 4.5, kind: 'dot' },
  { id: 9, x: 82, y: 38, size: 12, opacity: 0.16, delay: 0.3, duration: 6.8, kind: 'bokeh' },
  { id: 10, x: 78, y: 54, size: 3, opacity: 0.58, delay: 2.5, duration: 4.9, kind: 'dot' },
  { id: 11, x: 88, y: 46, size: 2.5, opacity: 0.64, delay: 0.7, duration: 5.3, kind: 'dot' },
  { id: 12, x: 18, y: 44, size: 4, opacity: 0.72, delay: 1.6, duration: 4.1, kind: 'star' },
  { id: 13, x: 11, y: 58, size: 16, opacity: 0.15, delay: 2.0, duration: 7.9, kind: 'bokeh' },
  { id: 14, x: 22, y: 72, size: 3, opacity: 0.66, delay: 0.9, duration: 4.7, kind: 'dot' },
  { id: 15, x: 14, y: 84, size: 2.5, opacity: 0.58, delay: 3.1, duration: 5.6, kind: 'dot' },
  { id: 16, x: 29, y: 88, size: 15, opacity: 0.13, delay: 1.3, duration: 7.2, kind: 'bokeh' },
  { id: 17, x: 42, y: 86, size: 3, opacity: 0.62, delay: 2.7, duration: 4.4, kind: 'dot' },
  { id: 18, x: 56, y: 90, size: 2.5, opacity: 0.54, delay: 0.4, duration: 5.8, kind: 'dot' },
  { id: 19, x: 66, y: 82, size: 3.5, opacity: 0.7, delay: 1.8, duration: 4.3, kind: 'dot' },
  { id: 20, x: 8, y: 36, size: 2.5, opacity: 0.55, delay: 2.4, duration: 5.0, kind: 'dot' },
  { id: 21, x: 72, y: 27, size: 2.5, opacity: 0.6, delay: 1.2, duration: 4.6, kind: 'dot' },
  { id: 22, x: 31, y: 66, size: 2, opacity: 0.45, delay: 0.6, duration: 5.9, kind: 'dot' },
  { id: 23, x: 69, y: 64, size: 2, opacity: 0.48, delay: 2.9, duration: 5.4, kind: 'dot' },
  { id: 24, x: 93, y: 12, size: 3, opacity: 0.6, delay: 1.5, duration: 4.8, kind: 'dot' },
]
</script>

<style scoped>
.festive-backdrop {
  position: fixed;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  background: radial-gradient(
    ellipse 72% 66% at 50% 48%,
    var(--crimson-center) 0%,
    var(--crimson-mid) 46%,
    var(--crimson-edge) 84%,
    var(--crimson-deep) 100%
  );
}

.crimson-glow {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at 50% 42%, rgba(255, 210, 128, 0.08) 0%, transparent 52%),
    radial-gradient(circle at 0% 0%, rgba(20, 1, 4, 0.25) 0%, transparent 40%),
    radial-gradient(circle at 100% 100%, rgba(20, 1, 4, 0.28) 0%, transparent 42%);
}

.sparkles-layer {
  position: absolute;
  inset: 0;
}

.sparkle {
  position: absolute;
  border-radius: 999px;
  animation-iteration-count: infinite;
  animation-timing-function: ease-in-out;
}

.festive-backdrop--paused .sparkle {
  animation-play-state: paused;
}

.sparkle.dot {
  background: radial-gradient(circle, #fff6d6 0%, #f7cb62 55%, transparent 100%);
  box-shadow: 0 0 8px rgba(255, 224, 130, 0.65);
  animation-name: twinkle-dot;
}

.sparkle.dot.dot--soft {
  animation-name: twinkle-dot-soft;
}

.sparkle.bokeh {
  background: radial-gradient(
    circle,
    rgba(255, 232, 168, 0.72) 0%,
    rgba(244, 198, 87, 0.24) 42%,
    rgba(244, 198, 87, 0.06) 68%,
    transparent 100%
  );
  animation-name: twinkle-bokeh;
}

.sparkle.star {
  background: #fff9e0;
  box-shadow:
    0 0 12px 3px rgba(255, 224, 130, 0.8),
    0 0 24px 6px rgba(244, 198, 87, 0.35);
  animation-name: twinkle-star;
}

@keyframes twinkle-dot {
  0%,
  100% {
    transform: scale(0.82);
    opacity: 0.45;
  }
  50% {
    transform: scale(1.22);
    opacity: 0.85;
  }
}

@keyframes twinkle-dot-soft {
  0%,
  100% {
    transform: scale(0.82);
    opacity: 0.32;
  }
  50% {
    transform: scale(1.22);
    opacity: 0.65;
  }
}

@keyframes twinkle-bokeh {
  0%,
  100% {
    transform: scale(0.85);
    opacity: 0.09;
  }
  50% {
    transform: scale(1.18);
    opacity: 0.18;
  }
}

@keyframes twinkle-star {
  0%,
  100% {
    transform: scale(0.82);
    opacity: 0.55;
  }
  50% {
    transform: scale(1.22);
    opacity: 0.95;
  }
}

.corner-art {
  position: absolute;
  height: auto;
  user-select: none;
  -webkit-user-drag: none;
  filter: drop-shadow(0 12px 26px rgba(26, 2, 5, 0.42));
}

.corner-art--top-left {
  top: 0;
  left: 0;
  width: clamp(190px, 27vw, 410px);
}

.corner-art--bottom-right {
  right: 0;
  bottom: 0;
  width: clamp(195px, 28vw, 430px);
  transform: translateY(28.2%);
}

/* Tablet portrait */
@media (max-width: 1024px) and (orientation: portrait) {
  .corner-art--top-left {
    width: clamp(190px, 34vw, 320px);
  }
  .corner-art--bottom-right {
    width: clamp(200px, 36vw, 335px);
  }
}

/* Mobile portrait: keep ornaments framing the corners cleanly without encroaching on hero text */
@media (max-width: 640px) {
  .corner-art--top-left {
    width: clamp(148px, 42vw, 200px);
    top: -6px;
    left: -6px;
    opacity: 0.94;
  }
  .corner-art--bottom-right {
    width: clamp(156px, 44vw, 210px);
    right: -6px;
    bottom: -6px;
    opacity: 0.94;
  }
}

/* Short landscape viewports (phones turned sideways) */
@media (max-height: 540px) {
  .corner-art--top-left {
    width: clamp(120px, 22vh, 210px);
  }
  .corner-art--bottom-right {
    width: clamp(125px, 24vh, 220px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .sparkle {
    animation: none;
  }
}
</style>
