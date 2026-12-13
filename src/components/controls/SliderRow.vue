<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'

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
  }>(),
  { min: -100, max: 100, step: 1, unit: '', disabled: false, hint: '' },
)

const emit = defineEmits<{ 'update:modelValue': [number] }>()

const editing = ref(false)
const draft = ref('')
// 本地镜像：连续点击 +/- 时不必等待父组件回传，数值能正确累加
const local = ref(props.modelValue)

watch(
  () => props.modelValue,
  (value) => {
    local.value = value
  },
)

const pct = computed(() => {
  const span = props.max - props.min
  if (span <= 0) return 0
  return Math.min(100, Math.max(0, ((local.value - props.min) / span) * 100))
})

const display = computed(() => {
  const v = local.value
  const body = Number.isInteger(v) ? String(v) : v.toFixed(1)
  return `${v > 0 ? '+' : ''}${body}${props.unit}`
})

const inputValue = computed(() => (editing.value ? draft.value : display.value))

function clamp(value: number) {
  return Math.min(props.max, Math.max(props.min, value))
}

function commit(value: number) {
  if (props.disabled) return
  const next = clamp(Number.isFinite(value) ? value : 0)
  local.value = next
  emit('update:modelValue', next)
}

function nudge(delta: number) {
  commit(local.value + delta)
}

function onFocus(event: FocusEvent) {
  editing.value = true
  draft.value = String(Math.round(local.value * 10) / 10)
  const el = event.target as HTMLInputElement
  nextTick(() => el.select())
}

function onInput(event: Event) {
  const raw = (event.target as HTMLInputElement).value
  draft.value = raw
  const cleaned = raw.replace(/[^\d+\-.]/g, '')
  const parsed = Number(cleaned)
  if (raw.trim() !== '' && Number.isFinite(parsed)) commit(parsed)
}

function onBlur() {
  editing.value = false
}

function onKeydown(event: KeyboardEvent) {
  const el = event.target as HTMLInputElement
  if (event.key === 'Enter') {
    el.blur()
  } else if (event.key === 'Escape') {
    draft.value = String(local.value)
    el.blur()
  } else if (event.key === 'ArrowUp') {
    event.preventDefault()
    nudge(props.step)
    draft.value = String(local.value)
  } else if (event.key === 'ArrowDown') {
    event.preventDefault()
    nudge(-props.step)
    draft.value = String(local.value)
  }
}
</script>

<template>
  <div class="srow" :class="{ 'is-disabled': props.disabled }">
    <div class="srow-head">
      <span class="srow-label" :title="props.hint || '双击归零'" @dblclick="commit(0)">{{ props.label }}</span>
      <div class="stepper">
        <button
          class="step-btn"
          type="button"
          :disabled="props.disabled || local <= props.min"
          aria-label="减小"
          @click="nudge(-props.step)"
        >
          −
        </button>
        <input
          class="step-input"
          :value="inputValue"
          :disabled="props.disabled"
          inputmode="decimal"
          :aria-label="`${props.label}数值`"
          @focus="onFocus"
          @input="onInput"
          @blur="onBlur"
          @keydown="onKeydown"
        />
        <button
          class="step-btn"
          type="button"
          :disabled="props.disabled || local >= props.max"
          aria-label="增大"
          @click="nudge(props.step)"
        >
          +
        </button>
      </div>
    </div>
    <div class="srow-track">
      <input
        type="range"
        :value="local"
        :min="props.min"
        :max="props.max"
        :step="props.step"
        :disabled="props.disabled"
        :style="{ '--p': pct + '%' }"
        @input="commit(Number(($event.target as HTMLInputElement).value))"
      />
      <span
        v-if="props.min < 0"
        class="srow-zero"
        :style="{ left: `${((0 - props.min) / (props.max - props.min)) * 100}%` }"
      />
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
  height: 24px;
}
.srow-label {
  font-size: 12.5px;
  color: var(--text-2);
  cursor: default;
  user-select: none;
}
.stepper {
  display: flex;
  align-items: center;
  gap: 1px;
  padding: 1px;
  border-radius: 7px;
  background: #0f1319;
  border: 1px solid var(--line-soft);
}
.step-btn {
  display: grid;
  place-items: center;
  width: 19px;
  height: 19px;
  border-radius: 5px;
  color: var(--muted);
  font-size: 13px;
  line-height: 1;
  transition: background 0.12s, color 0.12s;
}
.step-btn:hover:not(:disabled) {
  background: #1f2632;
  color: var(--text);
}
.step-btn:disabled {
  opacity: 0.3;
  cursor: not-allowed;
}
.step-input {
  width: 42px;
  height: 19px;
  padding: 0;
  background: transparent;
  border: none;
  outline: none;
  text-align: center;
  font-family: var(--mono);
  font-size: 11.5px;
  font-variant-numeric: tabular-nums;
  color: var(--text-2);
  border-radius: 5px;
}
.step-input:focus {
  background: #161c25;
  color: var(--text);
  box-shadow: inset 0 0 0 1px var(--accent-line);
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
