<template>
  <canvas ref="canvasRef" class="snowfall-canvas" aria-hidden="true" />
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = withDefaults(
  defineProps<{
    paused?: boolean
  }>(),
  {
    paused: false,
  },
)

interface SnowParticle {
  x: number
  y: number
  radius: number
  speedY: number
  driftX: number
  swayAmp: number
  swayFreq: number
  phase: number
  opacity: number
  soft: boolean
}

const canvasRef = ref<HTMLCanvasElement | null>(null)

let ctx: CanvasRenderingContext2D | null = null
let particles: SnowParticle[] = []
let width = 0
let height = 0
let dpr = 1
let rafId: number | null = null
let lastTimestamp = 0
let elapsed = 0
let reducedMotion = false
let resizeTimer: number | null = null

function createParticle(randomY: boolean): SnowParticle {
  const roll = Math.random()
  let radius: number
  let speedY: number
  let opacity: number
  let soft: boolean

  if (roll < 0.52) {
    // Distant fine snow specks
    radius = 0.9 + Math.random() * 0.95
    speedY = 14 + Math.random() * 14
    opacity = 0.24 + Math.random() * 0.22
    soft = false
  } else if (roll < 0.88) {
    // Mid-depth gentle white dots
    radius = 1.7 + Math.random() * 1.25
    speedY = 26 + Math.random() * 18
    opacity = 0.42 + Math.random() * 0.28
    soft = false
  } else {
    // Sparse closer soft-edged white dots for subtle depth
    radius = 2.8 + Math.random() * 1.5
    speedY = 40 + Math.random() * 20
    opacity = 0.52 + Math.random() * 0.24
    soft = true
  }

  return {
    x: Math.random() * (width || window.innerWidth),
    y: randomY ? Math.random() * (height || window.innerHeight) : -radius * 3 - Math.random() * 32,
    radius,
    speedY,
    driftX: -5 + Math.random() * 12,
    swayAmp: 6 + Math.random() * 16,
    swayFreq: 0.45 + Math.random() * 0.75,
    phase: Math.random() * Math.PI * 2,
    opacity,
    soft,
  }
}

function targetParticleCount(w: number, h: number): number {
  const area = w * h
  // Tasteful density: ~48 on mobile, ~85-105 on desktop
  return Math.max(38, Math.min(110, Math.round(area / 17500)))
}

function resizeCanvas() {
  const canvas = canvasRef.value
  if (!canvas) return

  const nextWidth = window.innerWidth
  const nextHeight = window.innerHeight
  dpr = Math.min(window.devicePixelRatio || 1, 2)

  width = nextWidth
  height = nextHeight

  canvas.width = Math.round(width * dpr)
  canvas.height = Math.round(height * dpr)
  canvas.style.width = `${width}px`
  canvas.style.height = `${height}px`

  ctx = canvas.getContext('2d')
  if (ctx) {
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
  }

  const desired = targetParticleCount(width, height)
  if (particles.length === 0) {
    particles = Array.from({ length: desired }, () => createParticle(true))
  } else if (particles.length < desired) {
    for (let i = particles.length; i < desired; i += 1) {
      particles.push(createParticle(true))
    }
  } else if (particles.length > desired) {
    particles.length = desired
  }

  if (reducedMotion) {
    drawFrame(0)
  }
}

function drawFrame(dt: number) {
  if (!ctx) return

  ctx.clearRect(0, 0, width, height)

  for (let i = 0; i < particles.length; i += 1) {
    const p = particles[i]

    if (dt > 0) {
      p.y += p.speedY * dt
      p.x += (p.driftX + Math.sin(elapsed * p.swayFreq + p.phase) * p.swayAmp) * dt

      if (p.y - p.radius * 2 > height) {
        particles[i] = createParticle(false)
        continue
      }
      if (p.x < -16) {
        p.x = width + 14
      } else if (p.x > width + 16) {
        p.x = -14
      }
    }

    if (p.soft) {
      const grad = ctx.createRadialGradient(p.x, p.y, 0, p.x, p.y, p.radius * 1.45)
      grad.addColorStop(0, `rgba(255, 253, 250, ${p.opacity})`)
      grad.addColorStop(0.55, `rgba(255, 250, 245, ${p.opacity * 0.55})`)
      grad.addColorStop(1, 'rgba(255, 250, 245, 0)')
      ctx.fillStyle = grad
      ctx.beginPath()
      ctx.arc(p.x, p.y, p.radius * 1.45, 0, Math.PI * 2)
      ctx.fill()
    } else {
      ctx.fillStyle = `rgba(255, 253, 250, ${p.opacity})`
      ctx.beginPath()
      ctx.arc(p.x, p.y, p.radius, 0, Math.PI * 2)
      ctx.fill()
    }
  }
}

function step(timestamp: number) {
  if (props.paused || document.hidden || reducedMotion) {
    rafId = null
    return
  }

  if (!lastTimestamp) {
    lastTimestamp = timestamp
  }
  const dt = Math.min((timestamp - lastTimestamp) / 1000, 0.05)
  lastTimestamp = timestamp
  elapsed += dt

  drawFrame(dt)
  rafId = window.requestAnimationFrame(step)
}

function startLoop() {
  if (reducedMotion || props.paused || document.hidden) return
  if (rafId !== null) return
  lastTimestamp = 0
  rafId = window.requestAnimationFrame(step)
}

function stopLoop() {
  if (rafId !== null) {
    window.cancelAnimationFrame(rafId)
    rafId = null
  }
}

function handleResize() {
  if (resizeTimer !== null) {
    window.clearTimeout(resizeTimer)
  }
  resizeTimer = window.setTimeout(() => {
    resizeCanvas()
  }, 120)
}

function handleVisibilityChange() {
  if (document.hidden) {
    stopLoop()
  } else {
    startLoop()
  }
}

watch(
  () => props.paused,
  (isPaused) => {
    if (isPaused) {
      stopLoop()
    } else {
      startLoop()
    }
  },
)

onMounted(() => {
  const media = window.matchMedia?.('(prefers-reduced-motion: reduce)')
  reducedMotion = Boolean(media?.matches)

  resizeCanvas()
  if (reducedMotion) {
    drawFrame(0)
  } else {
    startLoop()
  }

  window.addEventListener('resize', handleResize, { passive: true })
  document.addEventListener('visibilitychange', handleVisibilityChange)
})

onBeforeUnmount(() => {
  stopLoop()
  if (resizeTimer !== null) {
    window.clearTimeout(resizeTimer)
  }
  window.removeEventListener('resize', handleResize)
  document.removeEventListener('visibilitychange', handleVisibilityChange)
})
</script>

<style scoped>
.snowfall-canvas {
  position: fixed;
  inset: 0;
  z-index: 3;
  pointer-events: none;
}
</style>
