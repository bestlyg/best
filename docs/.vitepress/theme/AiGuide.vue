<script setup lang="ts">
import { onUnmounted, ref } from "vue";
import { withBase } from "vitepress";

const url = withBase("/llms.txt");
const busy = ref(false);
const message = ref("");
let timer: ReturnType<typeof setTimeout>;

async function copyGuide() {
  clearTimeout(timer);
  busy.value = true;
  try {
    const response = await fetch(url);
    if (
      !response.ok ||
      !response.headers.get("content-type")?.startsWith("text/plain")
    )
      throw Error("Unavailable guide");
    await navigator.clipboard.writeText(await response.text());
    message.value = "已复制指南";
  } catch {
    message.value = "请打开纯文本手动复制";
  } finally {
    busy.value = false;
    timer = setTimeout(() => (message.value = ""), 4000);
  }
}
onUnmounted(() => clearTimeout(timer));
</script>

<template>
  <div class="ai-guide">
    <div>
      <a :href="url" target="_blank" rel="noopener">AI 纯文本指南</a>
      <span>包含安装、导入、可运行示例和权限说明</span>
    </div>
    <button type="button" :disabled="busy" @click="copyGuide">
      <svg
        width="16"
        height="16"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="1.7"
        aria-hidden="true"
      >
        <rect x="8" y="8" width="13" height="13" rx="2" />
        <path d="M15 5V4a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h1" />
      </svg>
      <span aria-live="polite">{{ message || "复制给 AI" }}</span>
    </button>
  </div>
</template>

<style scoped>
.ai-guide {
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  align-items: center;
  justify-content: space-between;
  margin: 22px 0;
  padding: 15px 18px;
  border: 1px solid var(--vp-c-divider);
  border-radius: 10px;
  color: var(--vp-c-text-2);
  font-size: 14px;
  line-height: 1.7;
}
.ai-guide a {
  display: block;
  width: fit-content;
  font-weight: 600;
}
.ai-guide button {
  display: inline-flex;
  gap: 7px;
  align-items: center;
  border-radius: 6px;
  min-height: 38px;
  padding: 6px 12px;
  color: var(--vp-c-brand-1);
  background: var(--vp-c-brand-soft);
  font-weight: 500;
}
.ai-guide button:is(:hover, :focus-visible) {
  outline: 1px solid currentColor;
}
</style>
