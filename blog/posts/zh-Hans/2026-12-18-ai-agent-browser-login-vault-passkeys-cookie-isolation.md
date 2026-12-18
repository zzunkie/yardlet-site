---
title: "AI 代理浏览器登录：不暴露密码处理 2FA、通行密钥与 Cookie"
slug: ai-agent-browser-login-vault-passkeys-cookie-isolation
date: 2026-12-18
keywords: "AI 代理浏览器登录不暴露密码, Playwright MCP 登录凭证, 浏览器代理 Cookie 隔离, AI 代理 WebAuthn 通行密钥, AI 浏览器代理 2FA CAPTCHA, CDP 虚拟认证器, Chromium 仅限主机 Cookie"
description: "如何让编程代理登录真实网站，同时不把密码、TOTP 密钥或通行密钥私钥放进 LLM 上下文：封堵自动填充后的 6 条侧信道泄漏、临时 CDP WebAuthn 通行密钥，以及 Chromium Cookie 陷阱。"
---

大多数通过 Playwright MCP 给 Claude Code 或 Codex 接入浏览器的方案，处理登录时基本只有两种做法：导出一份明文 `auth.json` Cookie 文件，令牌一轮换就失效，还明文躺在磁盘上；或者把账号密码塞进提示词和环境变量里，让凭据永久留在模型服务商的对话日志中。

只要代理开始碰工作后台、预发布环境和多因素登录，这两种捷径很快就会失灵。在为编程代理开发内嵌 Chromium 宿主（[Yardlet](https://github.com/zzunkie/yardlet)）的过程中，我们碰到了所有浏览器代理架构都会遇到的三个问题：封堵自动填充后的侧信道泄漏、在不碰硬件密钥的前提下支持通行密钥，以及防止并发代理登录互相弄坏跨会话 Cookie。

## 代理与人工介入的边界该划在哪里

很多团队习惯按“模型能不能做到”来切分浏览器自动化，把 CAPTCHA 和通行密钥留给人。这套划分过时得很快。前沿模型已经能识别大量图片和文字 CAPTCHA，代理也能通过 Chrome DevTools Protocol（CDP）完成软件通行密钥签名。按“密钥由谁保管”和“账号封禁风险”来划界，站得住脚得多。

```diagram browser-auth-boundary
AI 代理 (Claude Code、Codex 等)
  |  可见内容: 无障碍快照 (敏感值为 <redacted>)、URL、邮件/短信验证码
  |  发起请求: 请求宿主保险库自动填充，或移交人工处理
  v
宿主侧本地保险库 (操作系统钥匙串，绝不向 LLM 暴露值)
  |  通过隔离 DOM / CDP 直接注入，不返回具体值也不返回长度:
  |    1. 网站密码 (隔离 JS 世界、原生 value setter)
  |    2. RFC 6238 TOTP 验证码 (仅填 30 秒动态码，不暴露种子)
  |    3. 专用软件通行密钥 (临时 CDP WebAuthn 虚拟认证器)
  v
人工接管
  |  按策略始终仅限本人操作:
  |    - 现有 Touch ID / iCloud / 手机硬件通行密钥
  |    - 支付卡与已保存地址
  |    - 未保存账号，或代理已经执行过 JS 的页面
  |    - CAPTCHA 与反机器人校验 (账号封禁与服务条款红线)
```

为了收窄提示词注入的波及范围，有两类凭据最好从一开始就排除在代理保险库之外。

第一类是 API 密钥和 Shell 凭据。浏览器表单只会在通过域名校验后，把密码发给对应的 HTTPS 源一次；但交给编程代理 Shell 的 API 密钥，只要一次顺手的 `echo` 或 `curl` 调试输出，就会永久落进无法编辑的服务商对话记录里。用本地 TLS 代理拦截 HTTPS 请求固然能兜住，代价却是在用户机器上留下一张受信任的根证书。

第二类是整库同步 1Password 或 Bitwarden。让自主运行的编程循环拿到所有银行登录和个人敏感凭据，一次提示词注入就足以演变成全账号事故。在操作系统钥匙串里单独维护一个小巧的委托保险库，并对敏感账号逐条加上生物识别确认，才能把风险关在笼子里。

## 宿主填完密码后必须封住的 6 条侧信道泄漏

宿主代填密码后只向模型返回一句简短确认（“已在 github.com 填入登录信息并提交，值未显示。”），确实能拦住模型直接看到输入内容，但秘密此刻已经躺在 DOM 里。只要下面这 6 条路径没有一起封死，被注入的网页或后续工具调用依然能把值读出来。

| 侧信道泄漏 | 封堵方式 |
|---|---|
| JS `eval` 读取 `.value` 或调用 `fetch()` | 在已填充的文档以及通过 `window.opener` 关联的标签页上，拒绝一切代理 JS 执行，直到主框架跳转或刷新。如果**填充前代理已经在该页面运行过 JS**，它可能提前埋了监听器，此时应直接拒绝自动填充并要求人工确认。 |
| 点击“显示密码”后截图 | 在已填充文档的同一生命周期内禁止截图，与禁用 JS 执行保持一致。如果页面上检测到双因素认证配置二维码，同样扣留截图，防止 TOTP 种子外泄。 |
| 无障碍树快照 | Blink 会把密码框的值替换成等长的 `•` 圆点，直接暴露精确长度。将密码输入框和已填充敏感值的节点（包括拆成 6 格的 OTP 输入框）统一替换成 `<redacted>`，同时隐藏内容与长度。 |
| 控制台日志与文本工具输出 | 丢弃已填充文档的控制台日志，并在所有文本类工具输出（URL、标题、网络日志、弹窗、报错）出口加一层统一清洗器：把过去 30 分钟内填过的任何敏感值，连同原文、JSON 转义、base64、hex 以及单重/双重百分号编码变体一并遮蔽。 |
| URL 重定向与 `GET` 表单提交 | 填充前检查表单的 `action` 和每个提交按钮的 `formaction`，确认目标属于该条目的 HTTPS 域名；绝不自动提交 `GET` 密码表单（包括漏写 `method="post"` 的表单）。在浏览器导航钩子（`OnBeforeBrowse`）里，只要 URL 夹带了已填充密码，就在发包前直接拦下跳转或重定向。 |
| 嵌入正规登录 iframe 的钓鱼页面 | 当输入框位于 iframe 内时，忽略模型传入的 URL，直接从 CDP `Page.getFrameTree` 读取 `securityOrigin`，沿着**直到主框架的整条祖先链**逐层校验，确保每一层都落在条目的可注册域名（`eTLD+1`）内。 |

至于填充动作本身，在 `Page.createIsolatedWorld` 里调用原生 HTML `value` setter，再派发 `input` 和 `change` 事件，就能稳稳写入 React 受控输入框，不必退回到模拟按键（`Input.insertText`）。这种方式把 DOM 节点直接绑定到当前文档，万一填充中途页面发生跳转，也会干净失败，不会误输到别处。

## 不碰硬件密钥，让代理用上通行密钥

通行密钥看起来天生排斥无人值守代理，因为平台认证器（Touch ID、Windows Hello、同步的 iCloud 密钥）都需要本人在场确认。遇到通行密钥就全交给人，自动化会频繁中断；把通行密钥关掉，账号安全又会倒退。

Chrome DevTools Protocol 提供了 **`WebAuthn.addVirtualAuthenticator`**，让宿主可以在用户硬件密钥之外并行运行专用的软件通行密钥。

1. 把人类通行密钥和代理通行密钥分开。现有的 Touch ID 和手机通行密钥继续只供本人登录使用。在需要代理无人值守登录的网站上，额外注册第二把专用软件通行密钥：先短暂挂载一个空的 CDP 虚拟认证器，点击网站的“添加通行密钥”，通过 `WebAuthn.credentialAdded` 和 `getCredentials` 拿回新建凭据，把私钥本地存进操作系统钥匙串（`attestation: "none"`，关闭可备份标记，不同步），随即卸载虚拟认证器。在网站的安全设置页里，它会作为一把独立通行密钥显示，随时可以单独撤销，完全不影响硬件密钥。
2. 每次只为单次签名临时挂载。代理请求通行密钥登录时，宿主先核对 RP ID 与标签页源站是否匹配，再挂载一个临时的 `ctap2` 内部虚拟认证器（开启 resident key 与用户验证），里面只放这一条凭据。等待最多 60 秒捕获一次 `WebAuthn.credentialAsserted` 事件后，递增签名计数器，立刻销毁虚拟认证器。挂载期间，虚拟认证器会遮蔽该标签页上的 Touch ID 和手机通行密钥，所以签完立即拆除非常关键。
3. 不向代理开放原始 CDP。只要代理工具不暴露原始 CDP 命令，页面里的 JavaScript 就调不到 `WebAuthn.getCredentials`，也读不到私钥。要求强制硬件证明（attestation）的企业站点会按规范拒掉 `"none"` 证明，让高安全等级账号自然留在人工接管范围内。

## 处理登录框跨域名或分步骤的真实网站

为了防住提示词注入，严格的域名绑定和字段类型校验必不可少，而大型生产站点的登录流程很快会从三个方向撞上边界情况。

### 1. 跨域名登录框、OOPIF 与 Public Suffix 边界

**Apple** 把登录表单放在嵌入 `account.apple.com` 和 `icloud.com` 的 `idmsa.apple.com` 跨进程 iframe（OOPIF）里。因为 OOPIF 运行在独立的 Chromium 渲染进程和 DevTools 会话中，它自己的 `Page.getFrameTree` 里没有父框架信息。如果校验采取“失败即拦截”策略，就会把它当成孤立框架，把所有 Apple 登录全部挡掉。解决办法是记录挂载时的父 DevTools 会话，到父会话的 `Page.getFrameTree` 里查该 OOPIF 的 frame ID；当 Chromium 省略了 `RemoteFrame` 条目时，再回退到 `DOM.getFrameOwner` 配合 `DOM.getDocument` 反查外层文档。

跨域名嵌入还带来第二个策略抉择。面向普通用户的密码管理器要么只核对 iframe 自身的源站（Chrome，靠人工点击兜底），要么弹窗问用户（Bitwarden）。到了无人值守代理这里，从输入框所在框架一路到顶层主框架的每一个源站，都必须属于该条目明确允许的站点列表，否则钓鱼页面就能套壳正规登录 iframe。遇到登录流程横跨多个域名的服务，比如 `icloud.com` 嵌入 `apple.com`，或者 **AWS**（按 Public Suffix List，`ap-northeast-1.signin.aws` 归到 `signin.aws`，而 `signin.aws.amazon.com` 归到 `amazon.com`），直接在保险库条目里明列两个站点，比顺着重定向链去猜域名等价关系稳妥得多。

### 2. 分步登录与多敏感字段企业表单

Google、Microsoft、Apple 这类两步登录流程里，隐藏输入框经常绊倒简单的单表单选择器。第一步的 DOM 里常藏着 `display: none` 或 `opacity: 0` 的密码框，第二步又常把邮箱藏在不可见的 `autocomplete="username"` 字段里。自动填充需要在第一步跳过不可见字段，并按标签页和域名把刚提交的用户名在内存中缓存约 5 分钟，这样走到第二步时依然知道该填或更新哪个账号。

企业表单还会加入额外字段和多个掩码密码框。**AWS IAM** 登录除了 IAM 用户名和密码，还要填 Account ID 或别名；如果两个账号的用户名都叫 `dev`，不把非敏感附加字段（`id`、`name`、`label`）连同登录条目一起存下来做匹配，就会撞车。不少企业应用还会把两个掩码框放在同一页（先填组织密码、再填用户 ID、再填个人密码）。如果见了两个密码框就一律按改密页面处理，就会覆盖掉错误的密码；把带 `new-password` 属性或两值一致的组合识别为改密，把中间夹了普通文本框的双密码框识别为多密码登录，两种场景都能正常跑通。

### 3. 被误判成手机号的双因素验证码框（`input__phone_verification_pin`）

为了阻止提示词注入把密码或验证码写进随便哪个文本框，我们的 TOTP 匹配器会拒绝手机号字段。结果 LinkedIn 的两步验证次次失败，翻开 DOM 一看就明白了：

```html
<input id="input__phone_verification_pin" name="pin" aria-label="Enter code" />
```

因为 `id` 里带了 `phone`，手机号排除规则抢先命中，把正规的验证器码输入框拒掉了。我们只好显式把 `"verification pin"` 认作一次性验证码，同时继续拦截 PIN 设置确认页常用的 `"verify PIN"`。提取用户名时也有同样的 DOM 噪音：如果不排除 `type="search"`、OTP 框、`tel-*` 字段和支付/地址字段，登录框旁边的搜索栏很容易覆盖掉已保存的用户名。

## 并发代理会话之间的 Cookie 隔离

代理登录成功后，会话状态就落在 Cookie 里。同时运行多个代理任务时，怎么共享或隔离这些 Cookie 是另一道坎。

多数团队最先想到的方案，是给每个任务分配一个独立的 Chromium 磁盘配置目录，再把人工登录后的 Cookie 复制到所有打开的任务目录里。放到 Chromium 和 CEF 里真跑起来，这套设计会撞上两类故障。

### Cookie 复制风暴与消失的多账号会话

如果每个打开的任务都在监听 Cookie 变化来捕获新登录，并向其他任务广播，很快就会卷进反馈循环。把任务 A 的 Cookie 复制进任务 B 到 F 时，它们的 Cookie 摘要一变，就会误把这次复制当成新登录，转头再广播给其他所有任务。

更麻烦的是，更新 Cookie 罐时要先删旧 Cookie 再写新 Cookie，并发读取刚好可能撞上另一个配置目录写到一半的空罐或半截罐，再把残缺数据广播给所有人。Google 这类服务把浏览器里所有已登录账号都放进同一份共享 Cookie 包里，一次空读取就能把所有打开任务里的账号瞬间全踢下线。在 5 个任务的多账号复现测试中，新增 1 个账号触发了 **7 次广播，而不是 1 次**；生产日志里甚至抓到过 1 分钟内跨越 11 到 13 个配置目录的 **8 次以上**级联复制，Cookie 数量在 `65`、`35`、`41`、`43` 之间来回跳。就算把循环停掉，拿一份缺少刚新增账号的 Cookie 罐去覆盖别的目录，还是会悄无声息地把那个新账号抹掉。

### Chromium 的仅限主机 Cookie 陷阱（`cef_cookie_t.domain`）

哪怕复制时机完全干净，Chromium 的 Cookie 模型里还藏着一个细微的 API 陷阱：

- Chromium 存储**仅限主机（host-only）**Cookie 时，域名不带前导点（`accounts.google.com`）。
- CEF 的 `set_cookie` 只有在 `cef_cookie_t.domain` 为**空字符串（`""`）**时才会创建仅限主机 Cookie；如果把读出来的 `accounts.google.com` 原样传进去，它会变成匹配子域名的**域 Cookie**（`.accounts.google.com`）。

只要复制把仅限主机 Cookie 变成了域 Cookie，网站服务端就再也无法替换或删除它，因为服务端发出的 `Set-Cookie` 响应头始终针对仅限主机 Cookie。等网站再次下发该 Cookie 时，浏览器就会把**两个同名 Cookie** 一起发回去（旧的域 Cookie 排在前面），直接让 Google OAuth 和账号流程报 `/CookieMismatch`。在 Porkbun 上，点击“Show Password Field”会删除仅限主机的 `npw` Cookie 并刷新页面，但复制变身出来的 `.porkbun.com` 域 Cookie 躲过了删除，页面就一直卡在无密码登录界面出不来。

### 默认共享，按需延迟拆分

彻底砍掉 Cookie 广播，两个问题一起消失了。

```diagram lazy-profile-split
默认状态 (人工浏览)
  任务 A、任务 B、任务 C  --->  [共享默认配置目录]
  - 人工在任意位置登录 -> 所有任务立即可用 (0 次复制)

任务 B 的代理发起自主登录
  (保险库填充、输入密码/OTP，或在登录页运行 JS)
  |
  v
延迟拆分 (每个任务最多一次)
  任务 A、任务 C  --->  [共享默认配置目录] (不受影响)
  任务 B          --->  [任务 B 独立磁盘配置目录]
                        - 按原始仅限主机形态 (domain == "") 克隆初始 Cookie
                        - 用过期覆盖预先清除形态冲突的 Cookie
                        - 跳过分区 CHIPS Cookie，不强行拉平
                        - 就地重新打开一次任务 B 的标签页，再重试登录
```

所有新任务默认共享同一个浏览器配置目录。人工浏览全程 0 次 Cookie 复制、0 竞态，也不多占额外的磁盘目录。隔离推迟到代理准备自主认证的那一刻才触发：宿主把该任务分叉进专属磁盘配置目录，严格保留仅限主机语义来克隆初始 Cookie（跳过分区 CHIPS Cookie，不破坏其分区属性），就地重新打开一次该任务的标签页，再让代理完成登录，全程不波及其他任务。

## 小结

如果你准备为编程代理做浏览器认证，先把下面四条规则立住，能避开大部分硬骨头。

1. 填充完成后锁住整个文档。光遮蔽工具输出远远不够，JS 执行、截图、控制台日志、无障碍节点（`<redacted>`）和夹带密码的 URL 跳转必须一起封住。
2. 通过 DevTools 校验完整祖先框架链，覆盖跨进程 iframe（OOPIF），只要解析不出父框架就按失败拦截。
3. 把代理通行密钥和硬件平台通行密钥分开。用临时的 CDP `WebAuthn.addVirtualAuthenticator` 在指定站点上跑通无人值守 WebAuthn，既不碰 Touch ID 密钥，也能单独撤销。
4. 不要在运行中的配置目录之间广播 Cookie。人工浏览共用默认配置目录，等到代理即将登录时再延迟拆分，克隆 Chromium Cookie 罐时务必分清仅限主机（`domain == ""`）与域 Cookie 的形态。

这些做法背后的完整威胁模型、实现细节和 Chromium QA 检查项都已经开源，收录在 [BROWSER_VAULT_DESIGN.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_VAULT_DESIGN.md) 和 [BROWSER_SESSION_ISOLATION.md](https://github.com/zzunkie/yardlet/blob/main/docs/BROWSER_SESSION_ISOLATION.md) 中。
