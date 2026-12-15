<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from "vue";
import { withBase, useRouter } from "vitepress";
import { data } from "./api.data";

const props = defineProps<{ language: "python" | "typescript" }>();
const entries = computed(() => data[props.language]);
const router = useRouter();
const input = ref("");
const showAll = ref(false);
watch(input, () => {
  showAll.value = false;
});
function url(slug: string, anchor?: string) {
  return (
    withBase(`/api/${props.language}/${slug}.html`) +
    (anchor ? "#" + anchor : "")
  );
}

function redirectBookmark() {
  const hash = window.location.hash.slice(1);
  if (!hash || document.getElementById(hash)) return;
  if (hash === "mount" || hash.startsWith("mount-")) {
    window.location.replace(url("mounts"));
    return;
  }
  if (hash === "observer" || hash.startsWith("observer-record")) {
    window.location.replace(url("sandboxplugin"));
    return;
  }
  if (hash === "logger" || hash.startsWith("logger-info")) {
    window.location.replace(
      url(props.language === "python" ? "logger-plugin" : "loggerplugin"),
    );
    return;
  }
  for (const { slug, members } of entries.value) {
    if (hash === slug || members.some(([, id]) => id === hash)) {
      window.location.replace(url(slug, hash === slug ? undefined : hash));
      return;
    }
  }
}
onMounted(() => {
  redirectBookmark();
  window.addEventListener("hashchange", redirectBookmark);
});
onUnmounted(() => window.removeEventListener("hashchange", redirectBookmark));

const normalize = (text: string) =>
  text.toLowerCase().replace(/[._\s()-]/g, "");
const query = computed(() => normalize(input.value));
const matches = computed(() => {
  const term = query.value;
  if (!term) return [];
  const found: { label: string; href: string; score: number }[] = [];
  for (const { key, slug, members, summary } of entries.value) {
    const name = normalize(key);
    if (name.includes(term) || summary.toLowerCase().includes(term))
      found.push({ label: key, href: url(slug), score: name === term ? 0 : 2 });
    for (const [path, id] of members) {
      if (path === "value") continue;
      const label = key + "." + path;
      if (normalize(label).includes(term))
        found.push({
          label,
          href: url(slug, id),
          score:
            normalize(label) === term || normalize(path) === term
              ? 1
              : normalize(path.split(".").at(-1)!) === term
                ? 2
                : 3,
        });
    }
  }
  return found.sort((a, b) => a.score - b.score);
});
function openFirst() {
  const first = matches.value[0];
  if (first) router.go(first.href);
}
</script>

<template>
  <div class="api-lookup" role="search" aria-label="当前语言 API">
    <div class="search-field">
      <svg
        width="18"
        height="18"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        stroke-width="2"
        aria-hidden="true"
      >
        <circle cx="10" cy="10" r="7" />
        <path d="m15 15 6 6" />
      </svg>
      <input
        v-model="input"
        type="search"
        aria-label="搜索符号、方法或字段"
        placeholder="搜索符号、方法或字段"
        autocomplete="off"
        spellcheck="false"
        @keydown.enter.prevent="openFirst"
      />
      <span v-if="!query">{{ entries.length }} 个定义</span>
    </div>
    <div v-if="query" class="results">
      <small role="status">{{
        matches.length
          ? `找到 ${matches.length} 项`
          : "没有匹配项，试试更短的名称"
      }}</small>
      <a
        v-for="result in matches.slice(0, showAll ? undefined : 8)"
        :key="result.href"
        :href="result.href"
        >{{ result.label }}</a
      >
      <button
        v-if="matches.length > 8"
        type="button"
        @click="showAll = !showAll"
      >
        {{ showAll ? "收起" : "查看全部结果" }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.api-lookup {
  margin-top: 26px;
  border-radius: 10px;
  border: 1px solid var(--vp-c-divider);
  background: var(--vp-c-bg-soft);
}
.api-lookup:focus-within {
  border-color: var(--vp-c-brand-1);
}
.search-field {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 0 14px;
  color: var(--vp-c-text-2);
}
input {
  min-width: 0;
  width: 100%;
  height: 46px;
  font-size: 15px;
  color: var(--vp-c-text-1);
}
svg,
span {
  flex: none;
}
span {
  font-size: 13px;
}
.results {
  border-top: 1px solid var(--vp-c-divider);
  padding: 10px 14px;
}
.results a {
  display: block;
  text-decoration: none;
  font: 14px/1.5 var(--vp-font-family-mono);
  padding: 7px 0;
}
.results a:hover {
  text-decoration: underline;
}
button {
  color: var(--vp-c-brand-1);
  font-size: 14px;
  padding: 8px 0;
}
@media (max-width: 600px) {
  .search-field span {
    display: none;
  }
  input {
    font-size: 16px;
  }
}
</style>
