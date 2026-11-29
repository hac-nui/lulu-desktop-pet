# 水豚噜噜 macOS Intel 验收记录

验收日期为 2026 年 11 月 29 日。版本为 `3.12.0-motion.19`，实机是 macOS Sonoma 14.6.1（23G93）和 Intel Core i7-9750H（`x86_64`）。应用内带 CPython 3.12.12、Aqua Tcl/Tk 8.6.14、Pillow 13.0.0、Pymunk 7.3.1 和 PyObjC 13.1。

| 项目 | 结果 |
| --- | --- |
| 独立应用包 | ZIP 完整，解压后签名通过递归严格校验。主程序为原生 x86_64，构建所需源码和素材的 SHA-256 复核一致。 |
| 桌面 | LaunchServices 成功启动并退出。窗口为 192 × 208 逻辑点，Retina 截取为 384 × 416 像素。验证了无标题栏、浮在普通窗口上方，以及角色外的透明区域。 |
| 菜单栏和输入 | 系统菜单可派发纯观赏、恢复和退出指令，隐藏后能重新显示。通过 Aqua 输入测试验证右键、Control 点击以及穿透状态的启用和恢复。 |
| 动画与橘子游戏 | 成品的 182 个片段全部能解码，Pymunk 能推进物理。成品冒烟跑到丢橘子待投掷阶段；源码 GUI 测试完成两轮丢橘子和一局三投投篮。 |
| 杯子和生活提醒 | 成品走过杯子的进入、扶稳和等待阶段，并显示短气泡。源码检查验证生活提醒卡片可以显示并回应，设置窗口可打开。 |

本次交付的 ZIP 文件名为 `Lulu-3.12.0-motion.19-macOS-x86_64.zip`。对应文件摘要、构建用源码和素材哈希见 [构建记录](macos-build-receipt.json)，成品启动和透明区域的机器可读检查见 [验收记录](macos-verification.json)。

## 实机验收范围

- 本次实机连接了一块 Retina 屏幕。外接屏位置有模拟测试，可在多屏机型上用实际硬件验证拖动和拔屏。
- Apple 芯片所需原生 Python 发行包与依赖轮子已核对。M 系列实机的 arm64 构建、图形界面、鼠标和触控板验收可以用同一份源码与脚本执行。
- 当前是供本机试跑的临时签名版本。公开上传到 GitHub Releases 前，为各架构生成 Developer ID 签名与 Apple 公证的分发包。 [Apple 公证流程](https://developer.apple.com/documentation/security/notarizing-macos-software-before-distribution)
