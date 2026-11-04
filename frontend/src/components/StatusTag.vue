<template>
  <el-tag :type="meta.type" :effect="effect" size="small" round>{{ meta.label }}</el-tag>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  kind: { type: String, default: 'record' },
  value: { type: [String, Number], default: null },
  effect: { type: String, default: 'light' }
})

const MAPS = {
  record: {
    0: ['待处理', 'info'],
    1: ['待挂接', 'warning'],
    2: ['已确认', 'success'],
    3: ['已退回', 'danger']
  },
  plan: {
    0: ['待审核', 'warning'],
    1: ['已发布', 'success'],
    2: ['已退回', 'danger']
  },
  order: {
    0: ['已派发', 'warning'],
    1: ['已完工', 'success'],
    2: ['已作废', 'info']
  },
  agent: {
    0: ['成功', 'success'],
    1: ['失败', 'danger'],
    2: ['部分成功', 'warning'],
    9: ['运行中', 'info']
  },
  severity: {
    轻: ['轻', 'info'],
    中: ['中', 'warning'],
    重: ['重', 'danger']
  }
}

const meta = computed(() => {
  const entry = MAPS[props.kind]?.[props.value]
  if (!entry) return { label: String(props.value ?? '-'), type: 'info' }
  return { label: entry[0], type: entry[1] }
})
</script>
