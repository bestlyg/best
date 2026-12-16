<script setup lang="ts">
import { withBase } from "vitepress";
import "./diagrams.css";
</script>

<template>
  <figure class="bs-figure architecture">
    <figcaption><span>架构图</span>从宿主应用到脚本进程</figcaption>
    <div class="canvas">
      <div class="zone">宿主应用</div>
      <a class="node" :href="withBase('/harness.html')">
        应用 / Agent 工具
        <small>身份、审批与工具参数</small>
      </a>
      <div class="stem" aria-hidden="true"></div>
      <a class="node" :href="withBase('/concepts/session.html')">
        Python 或 TypeScript SDK
        <small>SandboxSession 管理工作区与执行队列</small>
      </a>
      <div class="branches">
        <a class="node" :href="withBase('/volumes/vfs.html')">
          VFS / Volume<small>文件与权限</small>
        </a>
        <a class="node" :href="withBase('/backends.html')">
          Backend<small>分配与传输</small>
        </a>
        <a class="node" :href="withBase('/plugins/command.html')">
          Command<small>宿主函数</small>
        </a>
      </div>
      <div class="bridge">
        <span>执行请求 ↓</span>
        <span>↑ 结果与回调</span>
      </div>
      <div class="zone blue">执行环境</div>
      <a class="node blue" :href="withBase('/concepts/protocol.html')">
        Rust Runner<small>准备文件视图，启动隔离进程</small>
      </a>
      <div class="stem blue" aria-hidden="true"></div>
      <a class="node blue" :href="withBase('/concepts/runtime.html')">
        Bash / Python / Node.js
        <small>执行本次脚本</small>
      </a>
    </div>
  </figure>
</template>

<style scoped>
.canvas {
  --branch-gap: 12px;
}
.zone {
  color: var(--ink);
  text-align: left;
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 6px;
}
.architecture a.node {
  text-decoration: none;
}
.architecture a.node:is(:hover, :focus-visible) {
  border-color: var(--ink);
  outline: 2px solid var(--ink);
  outline-offset: 2px;
}
.canvas > .node {
  width: min(80%, 325px);
  margin: auto;
}
.stem,
.branches,
.bridge {
  position: relative;
}
.stem {
  height: 22px;
  color: var(--ink);
}
.stem::before,
.branches::before,
.bridge::before {
  content: "";
  position: absolute;
  left: 50%;
  top: 0;
  height: 100%;
  border-left: 1.5px solid currentColor;
}
.stem::after,
.branches a::after {
  content: "";
  position: absolute;
  left: 50%;
  transform: translateX(-45%);
  bottom: 0;
  border-inline: 4px solid transparent;
  border-top: 6px solid currentColor;
}
.branches {
  color: var(--ink);
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--branch-gap);
  padding-top: 32px;
}
.branches::before {
  height: 32px;
}
.branches a {
  position: relative;
}
.branches a::after {
  bottom: 100%;
}
.branches a:first-child::before,
.branches a:last-child::before {
  content: "";
  position: absolute;
  bottom: 100%;
  height: 16px;
  width: calc(100% + 2px + var(--branch-gap));
  border-top: 1.5px solid currentColor;
}
.branches a:first-child::before {
  left: 50%;
  border-left: 1.5px solid currentColor;
  border-top-left-radius: 6px;
}
.branches a:last-child::before {
  right: 50%;
  border-right: 1.5px solid currentColor;
  border-top-right-radius: 6px;
}
.bridge {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 26px;
  padding: 17px 0;
  font-size: 13px;
  color: var(--line);
}
.bridge span:first-child {
  text-align: right;
}
.bridge span:last-child {
  text-align: left;
}
.zone.blue {
  position: relative;
  border-top: 1px dashed var(--vp-c-divider);
  padding-top: 6px;
}
.zone.blue::after {
  content: "";
  position: absolute;
  left: 50%;
  top: -1px;
  bottom: -6px;
  border-left: 1.5px solid var(--line);
}
@container (max-width: 470px) {
  .canvas {
    --branch-gap: 6px;
  }
  .branches .node {
    font-size: 12px;
    padding-inline: 2px;
  }
}
</style>
