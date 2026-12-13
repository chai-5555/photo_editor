<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    label: string
    modelValue: number
    min?: number
    max?: number
    step?: number
    unit?: string
    disabled?: boolean
    hint?: string
    format?: (v: number) => string
  }>(),
  { min: -100, max: 100, step: 1, unit: '', disabled: false, hint: '', format: undefined },
)

const emit = defineEmits<{ 'update:modelValue': [number] }>()

const pct = computed(() => {
  const span = props.max - props.min
  if (span <= 0) return 0
  return Math.min(100, Math.max(0, ((props.modelValue - props.min) / span) * 100))
})

const display = computed(() => {
  if (props.format) return props.format(props.modelValue)
  const v = props.modelValue
  const text = Number.isInteger(v) ? String(v) : v.toFixed(1)
  return `${v > 0 ? '+' : ''}${text}${props.unit}`
})

function commit(value: number) {
  if (props.disabled) return
  const clamped = Math.min(props.max, Math.max(props.min, Number.isFinite(value) ? value : 0))
  emit('update:modelValue', clamped)
}
</script>

<template>
  <div class="srow" :class="{ 'is-disabled': props.disabled }">
    <div class="srow-head">
      <span class="srow-label" :title="props.hint || '双击归零'" @dblclick="commit(0)">{{ props.label }}</span>
      <span class="srow-value">{{ display }}</span>
    </div>
    <div class="srow-track">
      <input
        type="range"
        :value="props.modelValue"
        :min="props.min"
        :max="props.max"
        :step="props.step"
        :disabled="props.disabled"
        :style="{ '--p': pct + '%' }"
        @input="commit(Number(($event.target as HTMLInputElement).value))"
      />
      <span v-if="props.min < 0" class="srow-zero" :style="{ left: `${((0 - props.min) / (props.max - props.min)) * 100}%` }" />
    </div>
  </div>
</template>

<style scoped>
.srow {
  display: flex;
  flex-direction: column;
  gap: 2px;
}
.srow.is-disabled {
  opacity: 0.45;
}
.srow-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  height: 20px;
}
.srow-label {
  font-size: 12.5px;
  color: var(--text-2);
  cursor: default;
  user-select: none;
}
.srow-value {
  font-size: 12px;
  color: var(--muted);
  font-variant-numeric: tabular-nums;
  font-family: var(--mono);
  letter-spacing: -0.02em;
}
.srow-track {
  position: relative;
}
.srow-zero {
  position: absolute;
  top: 7px;
  width: 1px;
  height: 5px;
  background: #3a4354;
  transform: translateX(-50%);
  pointer-events: none;
}
</style>
