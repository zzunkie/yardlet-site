---
title: "让 Codex 三次审查 Claude Code 的补丁：揪出两个真回归，也有一次误判"
slug: codex-reviewed-claude-codes-patch
date: 2026-11-08
description: "在向 swift-winrt 提交一个五行修复前，我让 Codex 连续三次审查 Claude Code 写的补丁。前两轮揪出了两个货真价实的回归问题；第三轮是一次误判，顺着查下去还白改了两处。"
---

我开发了 [Yardlet](https://github.com/zzunkie/yardlet)，一款免费开源的 Mac 应用，可以在同一个窗口中并行运行 Claude Code、Codex 等编程代理。那一周我给自己的工作流定了个说法：“Claude Code 写，Codex 审”。换一个模型来看，往往能揪出第一个模型顺手带过的问题。

10 月 31 日，我正在试着做 Windows 版的 Yardlet，技术栈是 Swift 加 WinUI 3，底层用的是 WinRT 的 Swift 投影层 [swift-winrt](https://github.com/thebrowsercompany/swift-winrt)。

## `NavigationView.MenuItems` 上的 bug

在这个基于 Windows App SDK 1.7.250909003 的 WinUI 3 应用里，对 `NavigationView.MenuItems` 调用 `IVector<Object>.IndexOf` 时，找不到通过投影层追加进去的元素——甚至连 `GetAt` 刚刚返回的值都找不到。但对 `UIElementCollection` 调用 `IndexOf` 却能找到。

根因出在 swift-winrt 的支持代码里。当某个 WinRT API 接收 `Object` 参数、而调用方传入一个投影后的运行时类时，对方拿到的不是这个对象本身，而是一个临时造出来的 Swift 包装对象。这个包装对象在响应 `IUnknown` 的 `QueryInterface` 时返回的是它自己，于是每次类型转换都会产生一个新的 COM 身份（COM identity），原生代码按 COM 身份比对对象时自然对不上。

Claude Code 写出的修复只有五行：让 `AnyWrapper.toABI` 在遇到 `WinRTClass` 时，直接传递 `_getABI()` 返回的 `IInspectable` 指针。它还按仓库原有风格补了测试。只跑测试不打补丁时，111 项里有 2 项失败；加上补丁后全部通过。

## 为什么要再审一遍

这个补丁是要发给别人维护的开源项目的。那天晚上我给会话发了一句消息（译自韩语）：“这是提给外部仓库的改动，发出去之前再认真检查一遍吧。”

审查方换成了 Codex（GPT-6 Astra，extra-high 推理强度），它没有参与编写补丁。在 Claude Code 任务里，直接通过 Yardlet 的 `run_agent` 工具把它当子代理跑起来，结果会直接回到同一个对话中。传给它的是基准 commit、diff、Pull Request 草稿文本以及两次测试结果（未打补丁与打补丁后），但刻意没给它作者的结论。每一轮 Codex 都说明自己只读了源码，没有亲自重跑 Windows 测试。

## 第一轮：可组合子类上的 `GetRuntimeClassName`

第一轮审查在 UTC 14:05 返回，带回一个阻塞级问题。

对于没有 overrides 接口的可组合类（composable class）的 Swift 子类（例如测试组件里的 `BaseNoOverrides`），走新路径传过去的对象其实是 `WinRTClassWeakReference<BaseNoOverrides>`。共享的 `IInspectable` 虚表里的 `GetRuntimeClassName` 会试图把它转成 `WinRTClass`，转换失败后对象回报的类名就变成了 `WinRTClassWeakReference<…>`，而不是它真正的 WinRT 运行时类名。改动之前，旧包装器里包着真正的子类，所以回报的类名是对的。任何依赖运行时类名查找类型或 XAML 元数据的代码都会拿到错误结果。

为此补的一条测试在 CI 里修复前确实失败、修复后通过。现在虚表里的 `GetRuntimeClassName` 会穿透弱引用去取真实对象。

## 第二轮：`Resolve` 里的访问冲突

UTC 14:57 的第二轮审查又挖出了一个阻塞级问题。

支持代码里弱引用的 `Resolve` 方法，把 `toABI` 返回的指针交给了静态的 `AnyWrapper.queryInterface`，而后者是按 Swift 包装对象的内存布局去解这个指针的。加上第一处改动后，这个指针现在可能是原生 WinRT 对象，根本没有那种内存布局。

问题直接复现了。只带 `toABI` 和 `GetRuntimeClassName` 两处改动、不修这里时，测试进程在 `testResolveProjectedClass` 刚开始执行时就以 `0xC0000005`（访问冲突）直接崩溃，连测试汇总都打不出来。修复后，`Resolve` 改为通过 `toABI` 返回指针自身的虚表调用 `QueryInterface`，并在测试组件里新增了 `ReferenceTarget` 运行时类来覆盖这条路径。

## 第三轮：对 `GetWeakReference` 的一次误判

UTC 15:27 的第三轮审查提出了第三个阻塞级指控：称 `GetWeakReference` 现在会失败，因为它通过请求 Swift 自有接口的 `QueryInterface` 来解包对象，因此“测试全部通过”的结果不可能覆盖到这条路径。

对照代码和 CI 验证下来，这个判断是错的，最后被否决了。但顺着它排查的过程中，已经改进去两处并不需要的变动，后来全都回滚了。

## 最终结果

当天 UTC 17:33，Pull Request 正式提交：["Pass projected runtime classes as themselves where WinRT takes an Object"](https://github.com/thebrowsercompany/swift-winrt/pull/272)。最初的五行改动扩成了 16 个文件、+179 −6，其中绝大部分是测试代码和重新生成的测试绑定。在 GitHub Actions 的 Windows runner 上，测试应用在 Swift 6.2（debug）和 Swift 6.4.1（release）下均跑了 112 项测试、1 项跳过、0 项失败；`main` 分支原本是 110 项。

PR 说明里也写明了行为变化：对于非 Swift 子类的投影对象，现在传给 `Object` 参数的是 WinRT 对象本身，因此读回来会得到一个新的 Swift 实例（`===` 为 false），而 `==` 比较的是 COM 身份。

Yardlet 自己那份补丁也替换成了审查后的版本。截至 11 月 8 日，这个 PR 还没有收到评论或审核，只跑了一次静态扫描；构建与测试工作流在 fork 上尚未触发。

## 我现在怎么用这套流程

让写代码的同一个代理自己复查，它往往只会顺着自己原本的假设再走一遍。换第二个代理从代码和实测结果出发重新审视，揪出了两个真正的 bug——其中一个还是直接崩溃——而写补丁的会话和全绿的测试套件都没发现它们。

所以我现在给审查代理的输入只有 diff 和测试结果，不附带我自己的结论。同时也要记住，审查代理出错时的语气，和它说对时一样笃定：每一条阻塞级意见在采纳或驳回之前，都必须经过复现或 CI 验证。即便如此，第三轮那次误判还是多花了时间，也多折腾了两处最后不得不撤回的改动。

## 具体怎么跑起来

在 Yardlet 里，两个代理都使用各自的 CLI 和已有的登录态运行。一个 Claude Code 任务可以用 `run_agent` 把 Codex 当作子代理调用，直接在当前对话里读取审阅意见；也可以把两个任务分屏并排摆在一起。在 Git 仓库里，每个任务还能各自在独立的 worktree 中启动。配置方法见 [README](https://github.com/zzunkie/yardlet)，或者直接运行 `brew install --cask zzunkie/tap/yardlet` 安装。
