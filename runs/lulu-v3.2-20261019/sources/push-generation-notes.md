# 左右手推橘子关键帧

2026-10-19，内置 ImageGen，透明背景。参考项目 idle/frame_001.png（身份与衣着）及 fetch/frame_004.png（自然弯腰参考）。本轮没有使用外部付费 API。原始输出复制为 push-keyframes.png，保留原始 alpha。角色未整体镜像；六张关键帧按统一比例和脚底定位，复用离线 RIFE 20221029 / rife-v4.6。

## 完整提示词

Create an animation keyframe sprite sheet for this EXACT cute yellow 3D capybara Lulu, matching reference 1's identical face, proportions, orange on head, orange shorts and fish purse on IMAGE LEFT. Reference 2 only shows how Lulu can bend naturally; do not reuse its centered hands. Transparent background. Exactly SIX separate full-body poses in ONE horizontal row, generous transparent separation, no labels/text/no orange ball/no floor/no shadows. Same camera, same standing foot baseline, same scale, both feet planted in every pose, absolutely preserve the purse on image LEFT in all 6 poses (do NOT mirror character). Poses 1-3 push to IMAGE RIGHT: (1) standing with chin down, eyes looking down-right at a ball just outside the right foot, arms relaxed; (2) bend waist and knees naturally, reach right-side arm diagonally downward OUTSIDE right foot, open paw facing right touching an imaginary ball's left edge, paw around ankle height, other hand balances at waist; (3) same bent pose, pushing paw extends a little farther right at same ankle height, eyes track paw, feet stay planted. Poses 4-6 push to IMAGE LEFT, independently posed not mirrored: (4) standing chin down eyes down-left; (5) naturally bend and reach left-side paw down outside left foot, open paw facing left, purse stays on left and may tuck back; (6) same bent pose with paw a little farther left, feet planted. Each pose full body, only ONE face with exactly TWO eyes ONE mouth TWO arms TWO feet. Wide panoramic sheet. Make bends physically plausible, the reach low enough to push a small orange resting beside the foot, not a standing wave. Keep hat fruit, head shape, clothes, fish purse consistent. No colored matte, no blue spill, no lighting differences, no embedded balls.

## 复核

归一化 keys.png、10 组联系图及左右伸手/站起的全部脸部帧已人工查看。单脸、包带方向、连续伸手与脚底均已检查；无整身交叉淡入。运行时只读本地 WebP 图集，不加载 RIFE。接触点须以生产播放器合成中的实际手掌像素与球半径再次验收，不能仅凭生成图通过判断游戏成立。
