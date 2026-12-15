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

目录中只剩 `b.txt`。`listdir` / `listDir` 列举直接子项，返回的目录名带尾斜线。继续访问该目录时移除尾斜线，例如 `/workspace/out`。

## 选择文本或字节接口

- `read_file` / `readFile` 和 `write_file` / `writeFile` 使用 UTF-8。读取图片、压缩包和其他二进制内容时使用 `download`，写入使用 `upload`，数据分别为 Python `bytes` 和 TypeScript `Uint8Array`。
- 下载上限超出时会失败。单个上传最大 32 MiB。`exclusive` 要求目标尚不存在，适合首次生成报告。
- `rename` 只能在同一挂载下操作。跨卷搬运需要先复制并核对目标，再按权限决定是否移除源文件。
- `remove(path)` 移除文件。移除空目录时 Python 传 `directory=True`，Node 传第二个参数 `true`。

## 路径被拒绝时

检查路径是否包含空段、`.`、`..` 或反斜线，确认父目录存在。然后对照[挂载表](../volumes/vfs#bindings)、[卷能力](../volumes/capabilities)和[会话权限](./permissions)。列出文件不代表应用有权覆盖它。
