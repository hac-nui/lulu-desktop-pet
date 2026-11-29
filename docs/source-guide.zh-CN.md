# 水豚噜噜 V3.12 动作衔接试玩 源码

这是 Windows 陪伴升级候选的对应源码与运行图集。已处理的资源直接随程序构建。制作新素材时的方舟原片、本机个人设置以及开发者的凭证均不随便携包分发。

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
