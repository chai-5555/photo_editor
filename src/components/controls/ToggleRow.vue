<script setup lang="ts">
defineProps<{ label: string; modelValue: boolean; hint?: string }>()
defineEmits<{ 'update:modelValue': [boolean] }>()
</script>

<template>
  <div class="trow">
    <div class="trow-text">
      <span class="trow-label">{{ label }}</span>
      <span v-if="hint" class="trow-hint">{{ hint }}</span>
    </div>
    <button
      class="switch"
      :class="{ 'is-on': modelValue }"
      role="switch"
      :aria-label="label"
      :aria-checked="modelValue"
      @click="$emit('update:modelValue', !modelValue)"
    >
      <span class="knob" />
    </button>
  </div>
</template>

<style scoped>
.trow {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}
.trow-text {
  display: flex;
  flex-direction: column;
  line-height: 1.3;
}
.trow-label {
  font-size: 12.5px;
  color: var(--text-2);
}
.trow-hint {
  font-size: 10.5px;
  color: var(--muted-2);
}
.switch {
  position: relative;
  width: 38px;
  height: 22px;
  border-radius: 99px;
  background: #262c38;
  border: 1px solid var(--line);
  transition: 0.18s;
  flex: none;
}
.switch .knob {
  position: absolute;
  top: 2px;
  left: 2px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  background: #8b94a6;
  transition: 0.18s;
}
.switch.is-on {
  background: linear-gradient(135deg, #7c5cff, #4f8dff);
  border-color: transparent;
  box-shadow: 0 2px 10px rgba(124, 92, 255, 0.4);
}
.switch.is-on .knob {
  left: 18px;
  background: #fff;
}
</style>
