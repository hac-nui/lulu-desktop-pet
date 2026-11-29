# 水豚噜噜 · 桌面宠物

Windows 和 macOS 独立桌宠，包含小窝、橘子游戏和生活提醒。Windows x64 版完整解压后运行 Lulu.exe；Mac Intel 版解压后打开 Lulu.app。当前 Windows 为 motion.20 窄边框修正版，Mac 实机验收版本为 motion.19（Intel x86_64）。

源代码使用 [MIT](LICENSE)，角色和原创美术见[美术权利说明](ARTWORK-RIGHTS.md)。

## 在 macOS 本机运行和构建

Intel 与 Apple 芯片使用同一份源码。在对应芯片的 Mac 上用原生 Python 构建并验收，即可生成相应架构的 `Lulu.app`。请参阅 [macOS 使用、构建与验收指南](docs/macos-guide.zh-CN.md) 和 [本次 Intel 验收记录](docs/macos-verification.zh-CN.md)。

## 在 Windows 本机重新构建

在解压后的 Lulu-Source 目录打开 PowerShell。开发环境使用 Python 3.11（包括 Tk）。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:PYTHONPATH = 'src;tests'
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe src/main.py
.\.venv\Scripts\python.exe tools/build_executable.py --output release/Lulu-Motion-Windows-x64.zip --work runs/build-motion
.\.venv\Scripts\python.exe tools/verify_executable.py --archive release/Lulu-Motion-Windows-x64.zip --output runs/verify-motion.json
```

测试完整 GUI 场景时使用隔离的 Windows 配置。定时提醒的会话可用性与当前输入桌面相关。便携运行请看 docs/portable-guide.zh-CN.txt，变更与验收范围见同目录的 release、verification 文件。
