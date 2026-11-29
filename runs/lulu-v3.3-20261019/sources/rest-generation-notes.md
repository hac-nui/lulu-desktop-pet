# V3.3 休息动作素材来源

内置 ImageGen 生成四姿势原图 `rest-keyframes.png`，SHA256 `03a193c1b63a3d5cb9aec249a53cc1d99ec6feebfa949ea2aeec7a9a4a739bc8`。生成输出名 `exec-5296eef1-438c-4aa4-90a9-1461dffc2f58.png`。透明背景，沿用噜噜参考形象。

## 原始提示词

Production animation keyframe sheet, FOUR full-body poses in ONE horizontal row, transparent background, for this EXACT soft cute 3D golden capybara Lulu. Identical proportions, orange cheeks and shorts, small orange on head, pale green diagonal strap and fish purse always on IMAGE LEFT. Both feet planted on one common baseline, consistent scale and camera, generous separation. Exactly two ears, two eyes or eyelids, one mouth, two arms, two feet; no extra lumps, duplicate limbs, or extra accessories. Pose 1: a gentle standing stretch, arms raised above shoulders, eyes softly closed and tiny contented smile, feet planted. Pose 2: looks warmly toward viewer after stretching, both hands resting loosely in front of chest, upright relaxed body. Pose 3: holds ONE small pale mint ceramic mug with both hands at lower chest, presents it slightly toward viewer as an invitation to rest, warm smile and open friendly eyes; mug must not hide the fish purse or face. Pose 4: puts this same mug away close behind the fish purse on IMAGE LEFT; mug is only partly visible and hands lowered toward the bag, gentle smile. Keep poses gentle and physically plausible. Preserve the whole character, no mirror, no turning around. No text, symbols, floor, background or shadow. The mug is the only added object and only appears in poses 3 and 4. Wide panoramic sheet.

## 加工与检查

`tools/build_rest_clips.py` 使用裤腰注册、同一脚底基线和离线 RIFE 插帧，生成 stretch/look/cup-enter/cup-hold/cup-close 五段图集。hold 是保持姿势，配合运行时轻微呼吸，不声称 24 张独立动作素材。构建结果见 `../rest-candidate/validation.json`。

已查看整体联系表与举杯逐帧上半身表：五官、小包方向保持，杯子从包旁移到胸前，双手握杯。安装到开发资源清单共 51 段；真实桌面播放、完整动画衔接仍需最终验证，不以静帧检查替代。
