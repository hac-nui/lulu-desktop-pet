# V3.3 细腻触摸候选素材

内置 ImageGen，参考 `assets/lulu/idle/frame_001.png`；输出 `exec-517bec4b-ab01-44ff-9091-bf688caeb114.png` 已复制为同目录 `touch-keyframes.png`。透明背景，六姿势一行；尚未接入运行资源。

后续采用记录：`tools/build_touch_v33.py` 排除第三姿势，使用其余姿势制作5段图集（enter/hold/exit/nuzzle/boop），已接开发播放器。单独补图 touch-nuzzle.png 未采用。整体联系表、回蹭逐帧脸部及三大小生产回放已看；hold为保持姿势，不宣称独立运动帧。验证见 `../touch-candidate/validation.json`、`../touch-preview-scaled/validation.json`。原生验收仍待做。

## 完整提示词

Production animation keyframe sheet, SIX full-body poses in ONE horizontal row, transparent background. Reference image defines exact character identity: Lulu, soft cute 3D golden capybara, broad orange cheeks, orange shorts, tiny orange fruit with green leaf on head, pale green diagonal strap and small fish purse always on IMAGE LEFT. Same frontal camera, same full-body scale, same two feet planted on common ground baseline, generous nonoverlapping separation. Keep body shape and arms resting unchanged; subtle head/face acting only. Pose 1: eyes half closed, tiny contented smile, relaxed shoulders. Pose 2: eyes gently fully closed in pleasure, warm smile, head settles down just slightly. Pose 3: eyes softly closed, head gently tilted toward IMAGE LEFT by about 8 degrees as if nuzzling a hand, torso and feet remain upright. Pose 4: same gentle nuzzle toward IMAGE RIGHT, NOT a mirrored character; purse still IMAGE LEFT. Pose 5: a tiny surprised response to a nose tap, eyes round and open, small o-shaped mouth, head leans back just a little; no shock symbols. Pose 6: a gentle closed-eye blink with relaxed neutral mouth, frontal head upright. Exactly two ears, two eyes/eyelids, one mouth, two arms, two feet. No added nose shape, no extra limbs, no duplicated features, no hats besides the orange fruit, no human hand, no floor, shadow, text, background or decorative marks. Preserve plush soft 3D rendering and warm yellow/orange colors. Wide panoramic sprite sheet. All six characters entirely visible.

## 初审边界

已查看原图：半闭眼、闭眼放松、双向歪头、惊讶和眨眼已生成，小包未镜像。第三姿势嘴部缺乏清晰轮廓，不采用；其他姿势还需标准化注册、插帧后逐帧检查及运行时验证。原图边缘的细碎透明像素需按现有生产透明边缘流程处理，不能直接以生成成功作为验收。六姿势原图 SHA256 `7A941F4FB5095DA32FE5074C9A56877FEA5D19C444E7DEF647BD3033C865CA92`。

## 单独回蹭候选

输出 `exec-b0e5f638-de26-4844-8424-9ace633f30d6.png` 已复制为 `touch-nuzzle.png`。嘴部清晰，但实际倾斜方向与六姿势中的第四张相近，不能冒充已经补齐另一方向。尚未接入。

完整提示词：

One full-body transparent animation key pose of EXACT same soft 3D golden capybara Lulu from reference. Preserve frontal standing body, orange shorts, orange head fruit, pale green diagonal strap and fish purse on IMAGE LEFT, both feet planted. Gentle affectionate nuzzle: head leans subtly toward IMAGE LEFT about 8 degrees, eyes closed in soft upward arcs, a clearly visible small dark curved smiling mouth centered on lower orange muzzle. Mouth MUST be visible, do not omit it. Keep head proportions like reference, body upright, arms relaxed at sides, no stretching or squashing, no new accessories, human hands, text, symbols, floor, shadow. Exactly two ears, one mouth, two arms and feet. Full character with ample transparent margins.
