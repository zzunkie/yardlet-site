---
title: "在同一台 Mac 上实测八款编程代理应用的内存与 CPU 占用"
slug: agent-apps-memory-cpu
date: 2026-11-11
kind: 性能实测
description: "11 月 9 日和 10 日，我在同一台 MacBook Pro 上实测了 Yardlet 0.11.10 与另外七款编程代理应用：首次启动静置、十个任务同时流式输出、打开二十个浏览器标签页以及连续运行一小时。这里列出完整数据、Yardlet 表现更差的地方、表格未涵盖之处以及原始数据。"
---

我开发了 [Yardlet](https://github.com/zzunkie/yardlet)，一款免费开源的 Mac 应用，可以在同一个窗口中并行运行 Codex、Claude Code 等编程代理。

当初动手写它，是因为我常用的代理应用一直在吃光我的 Mac。只要同时跑上几个代理，那些 Electron 应用的内存占用就会越涨越高，所以我决定写一个原生的。不过那只是体感，不是实测。11 月 9 日和 10 日，我把 Yardlet 和大家真正在用的几款应用放到同一台 Mac 上，用完全相同的方法测了一遍。这篇文章就是那两天的记录。这些应用都在高频迭代，请把它当成一份带日期的快照，而不是排行榜。

## 测试范围与方法

共测试八款应用，均为 11 月 9 日时的最新公开发布版（T3 Code 取的是最新非 nightly 版本），每个安装包都校验过官方公布的 SHA-256 和 Apple 公证：Yardlet 0.11.10、Herdr 0.1.14（连同它的 herdr-core 服务端 0.1.19）、Conductor 0.93.0、cmux 0.65.2、Superset 2.0.6、T3 Code 0.1.7、Paseo 0.15.3 和 Orca 1.4.254。Yardlet 0.11.11 是在测试完成后才发布的，没有放进表格。Codex 官方应用和 Claude 官方应用也没列入，因为它们一启动就停在登录界面，而这次测试不登录任何账号。

全部测试都在同一台 MacBook Pro（M1 Pro，16 GB，macOS 15.6.1）上完成，机器上照常开着 Docker Desktop。每款应用都在全新的空白主目录里启动，没有任何已有配置或登录态。`claude` 和 `codex` 命令用的是替身脚本：行为与真实 CLI 一致，但不请求任何模型，因此没有流量离开本机，每个应用拿到的都是完全相同节奏的流式输出（每秒约 30 个片段）。

内存口径取 `phys_footprint`（即“活动监视器”里显示的“内存”一列）之和，涵盖 macOS 计入该应用名下的所有进程：应用主进程、网页渲染进程、GPU 辅助进程、WebView 调用的系统 WebKit 服务，以及它拉起的 shell 和本地服务端。Herdr 通过独立的 herdr-core 服务运行代理，macOS 不会自动把它算进应用里，所以我手动加回了 Herdr 的总计中。各应用的内存合计都不包含替身代理 CLI 本身。CPU 取采样期内的均值，每秒采样一次，100% 代表占满一个完整核心。

## 首次启动静置

每款应用首次打开后静置 60 秒，再采样 120 秒。按轮换顺序各跑三轮，表格里取中位那轮的结果。

| 应用 | 内存 | CPU | 初始界面 |
|---|---:|---:|---|
| Yardlet 0.11.10 | 53 MiB | 0.5% | 主页 |
| Herdr 0.1.14 | 77 MiB | 0.9% | 主窗口，未登录 |
| Conductor 0.93.0 | 153 MiB | 6.0% | 注册前的空白窗口 |
| cmux 0.65.2 | 193 MiB | 28.9% | 欢迎视频 |
| Superset 2.0.6 | 259 MiB | 0.2% | 登录页 |
| T3 Code 0.1.7 | 532 MiB | 1.2% | 引导页 |
| Paseo 0.15.3 | 537 MiB | 6.1% | 初始化设置 |
| Orca 1.4.254 | 675 MiB | 17.2% | 引导页 |

这组数据反映的是新用户第一次打开应用时初始界面的开销，而不是已登录并挂着真实项目时的开销。Conductor 和 Superset 不登录账号就无法进入下一步。cmux 首次启动会自动播放一段欢迎视频；第二次启动（不再播放视频）时，cmux 占用为 168 MiB、CPU 2.9%。

## 负载场景

负载测试要求应用能在不登录账号的前提下用对话视图接上替身代理，因此只有三款应用参与了这一轮：Yardlet、T3 Code 和 Paseo。所有点击和输入均由脚本驱动，三款应用操作步骤和窗口尺寸完全一致。每个场景跑一轮。

- **十个任务同时流式输出：** 十个各自带有长对话历史的任务同时流式输出约六分半钟，采样其中五分钟。
- **长任务切换：** 带着上述长历史，每 10 秒切到下一个任务并上下滚动，持续五分钟。
- **二十个浏览器标签页：** 在应用内置浏览器里打开二十个真实公开网页（GitHub 仓库、Pull Request 与 Issue；Apple、Python、MDN、React、Tailwind、Next.js、Kubernetes 和 TypeScript 官方文档；两篇维基百科条目、Stack Overflow、Hacker News、Reddit，以及 Vercel、Figma 和 MacBook Pro 产品页）；稳定一分钟后采样两分钟。
- **一小时持续会话：** 在上述状态（保持二十个标签页打开）下，每 5 分钟让三个任务各跑一轮两分钟的流式输出，浏览器每 30 秒切到下一个标签页，其间每 10 秒切换并滚动下一个任务。

| 场景 | Yardlet 0.11.10 | T3 Code 0.1.7 | Paseo 0.15.3 |
|---|---:|---:|---:|
| 十个任务同时流式输出 | 214 MiB · 45% | 867 MiB · 47% | 987 MiB · 67% |
| 长任务切换 | 275 MiB · 7% | 774 MiB · 8% | 845 MiB · 10% |
| 二十个浏览器标签页 | 2,474 MiB · 1.6% | 无内置浏览器 | 4,227 MiB · 90% |
| 一小时会话，内存 起始 → 结束 | 1,793 → 1,847 MiB | 798 → 908 MiB | 4,361 → 4,362 MiB |
| 一小时会话，CPU | 16% | 16% | 100% |

前三行的内存取采样期中位数；一小时场景列出首分钟与末分钟的内存以及平均 CPU。Yardlet 实际连续跑了两小时，表格展示的是第一小时的数据，第二小时结束时它的内存为 1,904 MiB。前两个场景里 Yardlet 只有 1 个进程，浏览器场景里是 27 个进程；Paseo 在浏览器场景下是 56 个进程。

T3 Code 没有内置浏览器，因此它的一小时会话里没有任何网页标签，而 Yardlet 和 Paseo 都挂着二十个标签页。它在一小时场景里更低的内存并不能和 Yardlet 直接横向对比；浏览器部分的对照是 Yardlet 对 Paseo。另外，T3 Code 跑的是 Claude Code 替身（因为它的 Codex 路径要求登录 ChatGPT），Yardlet 和 Paseo 跑的则是 Codex 替身。

## Yardlet 表现更差的地方

- 静置时，Superset 登录页的 CPU 占用比 Yardlet 更低：0.16% 对 0.48%。
- 在这批应用里，Yardlet 是唯一一款启动时就会拉起代理 CLI 的——它会启动一个 Codex app-server 读取账号信息。这次测试里跑的是替身脚本且未计入总内存，真实环境下它会增加额外内存开销。
- 打开二十个标签页让 Yardlet 吃掉了 2.5 GB 内存，大头都在浏览器的网页渲染进程里。虽然比同页面下 Paseo 的 4.2 GB 少，但已经是 Yardlet 在这篇文章里最高的数字。我这次没测 Yardlet 不开标签页的一小时会话，所以表格无法告诉你如果完全不用浏览器，它跑一小时会占多少内存。
- 在两小时会话期间，Yardlet 的主线程出现 264 次耗时达到或超过 0.25 秒的卡顿，其中 122 次发生在第一小时；中位数为 0.28 秒，最长一次 0.44 秒。这些卡顿是 Yardlet 自己记录的，其他应用没有同类日志，所以无法横向对比。

## 这份测试无法说明什么

代理 CLI 全是替身。真实模型、真实代理输出以及已登录状态下的应用都没有测，而且无论用哪款应用，真实的代理 CLI 本身都会吃掉不少内存。启动速度和实际交互跟手度也不在这次测量之内。

全部数据来自同一台 Mac。上面开着的 Docker Desktop 虚拟机占掉了大约 4.8 GB，空闲内存偏紧，负载场景尤为明显，CPU 读数也可能比内存更宽裕的机器偏高。而且每个负载场景只跑了一轮。

Herdr、cmux 和 Orca 这次只测了静置状态。它们都是在终端里展示代理，这和对话视图属于另一类对比，我这次没来得及跑完。Conductor 和 Superset 则在登录账号前无法进入工作界面。

## 自行复现与核验

表格背后的全部材料都附在本文旁边：

- [runs.csv](/blog/assets/agent-apps-memory-cpu/runs.csv)：每一轮运行的详细数据，含内存的中位数与峰值、CPU 的均值与 P95、进程数以及系统负载均值。其中也保留了第二次启动的数据、当晚晚些时候 Yardlet 与 Herdr 同场复测的数据，以及被剔除的两轮——那两轮卡在了空白主目录触发的 macOS“Keychain Not Found”弹窗上（正常有登录钥匙串的用户不会遇到），于是我重新测了那两款应用。
- [fake-codex.py](/blog/assets/agent-apps-memory-cpu/fake-codex.py) 与 [fake-claude.py](/blog/assets/agent-apps-memory-cpu/fake-claude.py)：测试所用的替身脚本。它们基于 Yardlet 仓库里的 [scripts/perf-bench](https://github.com/zzunkie/yardlet/tree/main/scripts/perf-bench) 扩展而来，补了几个被测应用会查询的响应。
- [sample-group.swift](/blog/assets/agent-apps-memory-cpu/sample-group.swift)：采样器，每秒用 `proc_pid_rusage` 读取应用包下及被 macOS 计入该应用名下的所有进程的 `phys_footprint` 和 CPU 时间。
- [汇总表格图片版](/blog/assets/agent-apps-memory-cpu/table.png)。

如果你想在自己的 Mac 上复现静置测试：下载对应发布版并校验 SHA-256 与公证，把 `HOME` 和 `CFFIXED_USER_HOME` 指向一个空目录并把替身脚本放到 `PATH` 最前面启动应用，若弹出钥匙串对话框就点取消，静置 60 秒后再运行采样器 120 秒即可。

如果以后再测，我会另写一篇标明日期的新文章，而不会直接改这篇文章里的数据。
