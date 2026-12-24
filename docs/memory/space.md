# 空间与请求授权

一个报表助手可以同时访问个人草稿和团队规则。运行周报任务时，用户只选了团队规则。**最终可读范围是宿主授权与本次选择的交集**，不是助手能访问的全部内容。

## 四个容易混淆的标识

| 标识 | 示例 | 表达什么 |
| --- | --- | --- |
| 租户 | `demo` | 隔开同名空间，不能在同一个范围里混入别的租户 |
| 主体 | `alice` | 谁发起本次操作，由宿主认证 |
| 空间 | `reports` | 读写授权和版本归属的单位，不是目录路径 |
| 说话人 | `user` | 原话由谁说出，可供画像策略筛选，不授予权限 |

## 从登录身份取得只读范围

```python
from best_memory import AccessContext, SpaceRef

private = SpaceRef("demo", "private")
team = SpaceRef("demo", "reports")
grant = AccessContext("demo", "alice", {private, team}, {private})
weekly = grant.narrow([team])
assert weekly.read_spaces == {team}
assert not grant.narrow([]).read_spaces
```

`grant` 能读两个空间，只能写私人空间。`weekly` 是 `ReadScope`，不能拿去更新团队规则。若要允许用户提交团队消息，由宿主重新检查业务权限并授予目标空间写权限，不能从目录名或 `speaker` 推导。

## 还能缩小到哪一条

`allowed_refs` / `allowedRefs` 限定精确版本。省略时按空间和其他策略检查；显式传空集合时不允许任何引用。已授权的 `rule-7@v1` 不自动覆盖 `rule-7@v2`。即使引用在名单中，撤回、过期或依赖失效仍会阻止交付。

对比[目录视图中的三种身份](./views)与[后台任务的重新授权](./scheduling)。前者解决每次请求能看到什么，后者解决排队结束后是否还能处理这个空间。
