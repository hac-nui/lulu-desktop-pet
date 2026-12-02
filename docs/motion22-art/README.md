# motion.22 美术来源

正面原画来自项目 references/canonical-base.png。喂食与捧杯各自使用同一正面锚点、单独生成的 121 帧、24 fps 的 Seedance 镜头。first.png 为输入参考，prompt.txt 为对应提示词，raw.mp4 为原始输出。两段输入的首尾参考相同。

运行桌宠和构建 Windows 包直接使用 assets/lulu 中的定稿图集。离线美术脚本依赖工作区 runs/lulu-motion20-short-paws/qa/bake_art.py 以及其引入的 motion.16、motion.17 辅助工具。在完整美术工作区根目录运行 build_art.py idle movie、cup_art.py、finish_edges.py、fallback.py。idle-frame_001 的高清图直接取 neutral((384,416))。角色逻辑坐标仍为 192×208，高清图为 384×416。
R2 以 review-ready 的核准 Source ZIP 为输入。在独立解包树加入 rebake_r2.py 和 stretch-raw.mp4，从工作区根目录运行该脚本，阶段参数依次为 movies everyday stretch grade film_rims fallback。原伸展片来自 lulu-action-batch-20261127/jobs/07-stretch/raw.mp4。脚本先绑定当前树的动画变换，再导入历史烘焙工具。阶段都以基线资产为输入，重复执行须重新解包。安装与运行不需要离线烘焙工具。
