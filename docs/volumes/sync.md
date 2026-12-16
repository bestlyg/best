# Sync 同步回写

同步模式为每次脚本执行建立一个临时文件视图。适合文件总量可控、希望在脚本成功后提交结果的任务。目录卷使用这条路径，私有工作区还可选[增量传输](../concepts/workspace#传输与提交)。

## 优势与限制

- **优势**　脚本反复读取同一份输入时可以直接读临时文件。写入先留在副本，宿主可以根据退出结果决定是否提交。
- **限制**　每轮都要列举并传输整个可见卷。即使脚本只用一个文件，其他文件也会占用准备时间和容量预算。
- **如何选择**　输入量小、每次几乎全读，或环境不允许挂载时选同步。反复编辑大型工作区可用[增量传输](../concepts/workspace#传输与提交)，服务卷只读少量内容时选[按需挂载](./modes)。

## 一次执行的三个阶段

1. **准备**。SDK 递归列举可见条目，读取正文并为允许覆盖的文件记录版本。单卷最多 4,096 个条目和 32 MiB 文件正文，目录也计入条目数。
2. **执行**。运行时将视图交给脚本。脚本进程写入的是本次视图。默认退出码非零时不提交这次脚本的卷差异。
3. **提交**。SDK 比较原始树和结果树，校验路径、操作能力与版本，再从深到浅删除旧条目，从浅到深创建目录并写入文件。版本不符时拒绝覆盖。

## 验证失败时的可见内容

在[已打开的默认会话 s](../advanced#用一个最小会话运行各页示例) 中运行这两步。第一次直接写入已完成，后续脚本以 7 退出，最终读取到的仍为 `before`。

::: code-group
```python [Python]
await s.write_file("/workspace/state", "before")
r = await s.bash("echo after > workspace/state; exit 7")
assert r.exit_code == 7
assert await s.read_file("/workspace/state") == "before"
```
```ts [TypeScript]
await s.writeFile("/workspace/state", "before")
const r = await s.bash("echo after > workspace/state; exit 7")
console.log(r.exitCode, await s.readFile("/workspace/state"))
```
:::

## 哪些操作不能回滚

逐文件提交时，后一个文件失败不会自动撤回已经成功的写入。脚本调用 [Command](../plugins/command) 产生的外部副作用和 [FUSE](./fuse) 实时写入也不会被同步机制撤回。

若任务要求整批结果同时生效，先输出到私有工作区，在宿主完整校验后，再由具有事务能力的目标系统一次提交。
