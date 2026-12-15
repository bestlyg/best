<script setup lang="ts">
import { computed, nextTick, onMounted, watch } from "vue";
import { useData, withBase } from "vitepress";

const { page } = useData();
const sections = [
  ["Python", "api/python"],
  ["TypeScript", "api/typescript"],
  ["TOML", "toml"],
];
const current = computed(() =>
  sections.find(([, path]) => page.value.relativePath.startsWith(path)),
);

// VitePress opens the active group, but leaves the drawer at its old scroll
// position. Move only the drawer, preserving the document and hash target.
async function revealPage() {
  await nextTick();
  const nav = document.getElementById("VPSidebarNav");
  const drawer = nav?.closest<HTMLElement>(".VPSidebar");
  const active = nav?.querySelector<HTMLAnchorElement>(".is-active > .item a");
  if (!nav || !drawer || !active) return;
  nav.querySelector('a[aria-current="page"]')?.removeAttribute("aria-current");
  active.setAttribute("aria-current", "page");
  const row = active.getBoundingClientRect();
  const top =
    drawer.querySelector(".curtain")?.getBoundingClientRect().bottom ?? 0;
  const height = drawer.clientHeight - top;
  if (row.top < top + 12 || row.bottom > drawer.clientHeight - 32) {
    drawer.scrollTop += row.top - top - height * 0.4;
  }
}
onMounted(revealPage);
watch(() => page.value.relativePath, revealPage, { flush: "post" });
</script>

<template>
  <div
    v-if="current"
    class="reference-tabs"
    role="group"
    aria-label="选择参考手册"
  >
    <a
      v-for="[label, path] in sections"
      :key="path"
      :href="withBase('/' + path + '.html')"
      :aria-current="current[1] === path ? 'true' : undefined"
      >{{ label }}</a
    >
  </div>
</template>
