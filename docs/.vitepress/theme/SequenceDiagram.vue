<script setup lang="ts">
import "./diagrams.css";

type Lane = 1 | 2 | 3;
defineProps<{
  title: string;
  actors: [string, string, string];
  steps: [from: Lane, to: Lane, label: string, kind?: "reply"][];
}>();
</script>

<template>
  <figure class="bs-figure sequence">
    <figcaption><span>时序图</span>{{ title }}</figcaption>
    <div class="canvas">
      <div class="actors">
        <div v-for="actor in actors" :key="actor" class="node">{{ actor }}</div>
      </div>
      <div class="messages">
        <div aria-hidden="true" class="lifelines">
          <i v-for="actor in actors" :key="actor"></i>
        </div>
        <div
          v-for="([from, to, label, kind], i) in steps"
          :key="i"
          class="message"
          :class="{ reverse: from > to, reply: kind === 'reply' }"
          :style="{
            gridColumn: Math.min(from, to) * 2 + ' / ' + Math.max(from, to) * 2,
            gridRow: i + 1,
          }"
        >
          <span class="sr-only"
            >{{ actors[from - 1] }} 到 {{ actors[to - 1] }}，</span
          >
          <span class="label">{{ label }}</span>
          <i class="tip" aria-hidden="true"></i>
        </div>
      </div>
    </div>
  </figure>
</template>

<style scoped>
.actors,
.lifelines,
.messages {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.actors .node {
  margin-inline: 4%;
}
.messages {
  position: relative;
  /* A pair of equal tracks per actor puts arrows on lane centres. */
  grid-template-columns: repeat(6, minmax(0, 1fr));
  padding-bottom: 18px;
}
.lifelines {
  position: absolute;
  inset: 0;
}
.lifelines i {
  justify-self: center;
  border-left: 1px dashed var(--line);
  opacity: 0.52;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  clip-path: inset(50%);
  white-space: nowrap;
  overflow: hidden;
}
.message {
  position: relative;
  padding-block: 12px 3px;
  border-bottom: 1.5px solid var(--ink);
  color: var(--ink);
}
.label {
  display: inline-block;
  background: var(--vp-c-bg);
  color: var(--vp-c-text-1);
  padding-inline: 5px;
}
.tip {
  bottom: -4.5px;
  right: 0;
}
.reverse .tip {
  left: 0;
  transform: rotate(180deg);
}
.reply {
  color: var(--diagram-blue);
  border-color: currentColor;
  border-bottom-style: dashed;
}
@container (max-width: 470px) {
  .actors .node {
    margin-inline: 2px;
  }
  .message {
    font-size: 13px;
  }
  .label {
    margin-inline: -16%;
    padding-inline: 3px;
  }
}
</style>
