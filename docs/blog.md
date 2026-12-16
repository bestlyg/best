---
description: BestSandbox 的开发手记，记录设计选择、实际测量和踩过的坑。
aside: false
lastUpdated: false
---

<script setup>
import { withBase } from "vitepress"
import { data as posts } from "./.vitepress/theme/posts.data"
</script>

# 博客

在这里聊聊开发 BestSandbox 时遇到的问题，以及我们如何用实验验证想法。

<article v-for="post in posts" :key="post.url" class="blog-entry">
  <time :datetime="post.date">{{ post.date }}</time>
  <h2><a :href="withBase(post.url)">{{ post.title }} <span aria-hidden="true">→</span></a></h2>
  <p>{{ post.description }}</p>
</article>

<style scoped>
.blog-entry {
  margin-top: 32px;
  padding-top: 24px;
  border-top: 1px solid var(--vp-c-divider);
}
.blog-entry time {
  color: var(--vp-c-text-2);
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}
.blog-entry h2 {
  margin: 8px 0;
  padding: 0;
  border: 0;
}
.blog-entry a {
  font-weight: 600;
  text-decoration: none;
}
.blog-entry a:hover {
  text-decoration: underline;
}
.blog-entry p {
  margin-top: 8px;
}
</style>
