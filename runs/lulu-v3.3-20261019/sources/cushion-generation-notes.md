# 小窝配色候选

后续采用：`tools/build_nest_details.py` 提取两块最大连通主体、移除游离透明边缘碎点，统一160x24并按既有alpha门槛处理，安装为assets/lulu/nest/cushion-blue.png和cushion-pink.png。保留原mint文件不改。菜单实时换色不改小窝锚点、动作和位置；旧设置默认mint。已完成三大小/三颜色的生产回放，静态合成图确认坐垫在脚底/坐姿接触位置。原生层级与其他硬件仍需单独验收。

内置 ImageGen，参考 `assets/lulu/nest/cushion.png`，输出 `exec-f24cdd9a-70b9-4d18-bcc8-beb2c90a2787.png` 本地保存为 `cushion-colors.png`。两种颜色：浅蓝与浅粉。保留原有浅绿。尚未安装；后续需要连通主体提取、统一160x24尺寸、透明边缘检查和坐姿接触点验收，不改变既有锚点。

## 完整提示词

Create exactly TWO color variants of the reference cushion as an animation asset sheet on genuinely transparent background. Preserve the reference silhouette precisely: a VERY WIDE and VERY SHALLOW oval padded cushion, width about 6.7 times height, seen almost edge-on from front, soft fabric, one thin dark stitched rim, subtle tuft seams, no objects on it. First cushion pale powder blue; second cushion pale rose pink. Arrange the two cushions vertically, same size and shape, large clear transparent gap, entire silhouettes visible. Do NOT turn them into round top-down pillows, thick beds, bowls or nests. No feet, backrest, tassels, logos, text, ground, shadows outside silhouette, or background. Match reference soft 3D toy rendering and tiny desktop sprite style. This is color-only variation; identical geometry and perspective for both.
