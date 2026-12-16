<script setup lang="ts">
import "./diagrams.css";

defineProps<{
  title: string;
  steps: [question: string, branch: string, outcome: string, next: string][];
  end: string;
}>();
</script>

<template>
  <figure class="bs-figure decision">
    <figcaption><span>流程图</span>{{ title }}</figcaption>
    <div class="canvas">
      <template
        v-for="[question, branch, outcome, next] in steps"
        :key="question"
      >
        <div class="node">{{ question }}</div>
        <div class="edge across">
          <span>{{ branch }}</span>
          <i class="tip" aria-hidden="true"></i>
        </div>
        <div class="node blue">{{ outcome }}</div>
        <div class="edge down">
          <span>{{ next }}</span>
          <i class="tip" aria-hidden="true"></i>
        </div>
      </template>
      <div class="node blue">{{ end }}</div>
    </div>
  </figure>
</template>

<style scoped>
.canvas {
  display: grid;
  grid-template-columns: minmax(0, 1fr) clamp(46px, 14%, 84px) minmax(0, 1fr);
}
.node:not(.blue),
.canvas > :last-child {
  grid-column: 1;
}
.edge {
  position: relative;
  display: grid;
  color: var(--line);
  font-size: 13px;
  font-weight: 500;
}
.across {
  align-self: center;
  border-bottom: 1px solid currentColor;
  padding-bottom: 2px;
  transform: translateY(-50%);
}
.across .tip {
  bottom: -4.5px;
  right: 0;
}
.down {
  grid-column: 1;
  height: 40px;
  align-content: center;
  justify-self: start;
  margin-left: 50%;
  border-left: 1px solid currentColor;
  padding-left: 9px;
}
.down .tip {
  left: -4px;
  bottom: 0;
  transform: rotate(90deg);
}
</style>
