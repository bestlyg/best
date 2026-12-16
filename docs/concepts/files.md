# 文件操作

同一个文件在三层有不同的路径写法。向宿主 API 传 `/workspace/out/value.txt`，在 Bash、Python、TypeScript 或 JavaScript 脚本中使用 `workspace/out/value.txt`，实现卷时收到的相对路径是 `out/value.txt`。目录分隔符统一用 `/`。

## 从创建到重命名

在[已打开的空会话 s](../advanced#用一个最小会话运行各页示例) 中执行。操作由宿主直接调用卷，无需分配执行实例。

::: code-group
```python [Python]
await s.mkdir("/workspace/out")
await s.write_file("/workspace/out/a.txt", "42", exclusive=True)
await s.rename("/workspace/out/a.txt", "/workspace/out/b.txt")
assert await s.download("/workspace/out/b.txt", max_bytes=8) == b"42"
print(await s.listdir("/workspace/out"))
```
```ts [TypeScript]
await s.mkdir("/workspace/out")
await s.writeFile("/workspace/out/a.txt", "42", { exclusive: true })
await s.rename("/workspace/out/a.txt", "/workspace/out/b.txt")
const bytes = await s.download("/workspace/out/b.txt", 8)
console.log(new TextDecoder().decode(bytes), await s.listDir("/workspace/out"))
```
:::

目录中只剩 `b.txt`。`listdir` / `listDir` 返回直接子项数组。每个条目的 `name` 是不带斜线的名称，`type` 为 `file` 或 `directory`。文件的 `size` 按字节计，未知时留空。`version` 为可选版本标识。字段见 [Python VolumeEntry](../api/python/volumeentry) 和 [TypeScript VolumeEntry](../api/typescript/volumeentry)。

## 选择文本或字节接口

<div class="choice-table">

| 接口 | 优势与适用场景 | 代价与限制 |
|---|---|---|
| UTF-8 文本 | 用 `read_file` / `readFile` 和 `write_file` / `writeFile` 直接处理源码、CSV 或 JSON 字符串 | 按 UTF-8 编解码，不适合压缩包、图片和其他编码的原始字节 |
| 二进制 | 用 `download`、`upload` 保留原始字节，Python 使用 `bytes`，TypeScript 使用 `Uint8Array` | 调用方需要处理编码和内存占用。单次上传最多 64 MiB，超过下载上限也会失败 |

</div>

- 首次生成报告时可传 `exclusive`，要求目标尚不存在。
- `rename` 只能在同一挂载下操作。跨卷搬运需要先复制并核对目标，再按权限决定是否移除源文件。
- `remove(path)` 移除文件。移除空目录时 Python 传 `directory=True`，Node 传第二个参数 `true`。

## 路径被拒绝时

检查路径是否包含空段、`.`、`..` 或反斜线，确认父目录存在。然后对照[挂载表](../volumes/vfs#bindings)、[卷能力](../volumes/capabilities)和[会话权限](./permissions)。列出文件不代表应用有权覆盖它。
