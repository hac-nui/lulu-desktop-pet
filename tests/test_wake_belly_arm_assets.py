"""针对 wake 唤醒落臂与护肚/挠肚三图集单轮廓修复的回归测试。"""

from __future__ import annotations

import json
from pathlib import Path
import shutil
import tempfile
import unittest

import cv2
import numpy as np
from PIL import Image

from lulu_pet.animation import SpriteAnimator
from lulu_pet.clip_library import ClipLibrary
from lulu_pet.desktop_image import color_key_image

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets" / "lulu"
CLIPS = ASSETS / "clips"
FPS = 30

# 本次修复的四条新图集及其原基线文件与帧数
TARGETS = {
    "wake": ("wake-motion7-arms.webp", "wake.webp", 48),
    "act-tickle": ("act-tickle-motion7-arms.webp", "act-tickle-motion5.webp", 66),
    "act-belly_guard": ("act-belly_guard-motion7-arms.webp", "act-belly_guard-motion5.webp", 36),
    "act-belly_peek": ("act-belly_peek-motion7-arms.webp", "act-belly_peek-motion5.webp", 27),
}


def visible(image: Image.Image) -> bytes:
    """返回预乘 RGBa 字节流，用于精确比较可见像素（忽略全透明区 RGB 噪声）。"""
    return image.convert("RGBa").tobytes()


def detached_semi_ghost_count(image: Image.Image, box: tuple[int, int, int, int]) -> int:
    """统计局部区域内远离不透明主体（超出 2px 抗锯齿边缘）的半透明重影像素数。"""
    alpha = np.asarray(image.crop(box))[:, :, 3]
    solid = (alpha >= 220).astype(np.uint8)
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    rim = cv2.dilate(solid, kernel)
    semi = (alpha >= 20) & (alpha <= 216)
    return int((semi & (rim == 0)).sum())


def color_key_arm_components(image: Image.Image) -> int:
    """按 1.965x 实机去色键渲染后检查主体连通域数量（防止出现悬空断臂或双轮廓碎块）。"""
    scaled = image.resize((round(192 * 1.965), round(208 * 1.965)), Image.Resampling.LANCZOS)
    keyed = color_key_image(scaled)
    mask = (np.asarray(keyed)[:, :, 3] > 0).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    # 过滤掉 1-2px 孤立锯齿点，只计真实可见主体块（面积 >= 12px）
    return sum(1 for area in stats[1:, cv2.CC_STAT_AREA] if area >= 12)


class WakeBellyArmAssetTests(unittest.TestCase):
    def setUp(self):
        self.library = ClipLibrary(CLIPS, cache_limit=4)
        with Image.open(ASSETS / "idle/frame_001.png") as idle:
            self.idle = idle.convert("RGBA")
        self.idle_visible = visible(self.idle)

    def _decode(self, name: str, filename: str, count: int) -> list[Image.Image]:
        return self.library._decode(name, filename, count)

    def test_wake_repairs_lowering_double_arms_and_preserves_anchors_and_untouched_frames(self):
        """验证 wake-motion7-arms.webp 仅修复 37..39 帧双臂，其余帧、头部、小包与双脚原样保留。"""
        new_file, old_file, count = TARGETS["wake"]
        self.assertTrue((CLIPS / new_file).is_file(), new_file)
        before = self._decode("wake", old_file, count)
        after = self._decode("wake", new_file, count)
        self.assertEqual(len(after), count)

        # 未确认问题的 0..36 与 40..47 帧必须逐像素保持一致（含 rise-to-hand 0..31 共享帧与首尾锚点）
        for index in (*range(0, 37), *range(40, 48)):
            self.assertEqual(visible(before[index]), visible(after[index]), f"wake[{index}] 不应改动")
        self.assertEqual(visible(after[0]), visible(self.library.frame("sleep-loop", 100)))
        self.assertEqual(visible(after[-1]), self.idle_visible)
        # This test compares the motion.7 atlases. Later shared-frame repairs
        # are checked against both active clips below.
        rise = self._decode("rise-to-hand", "rise-to-hand.webp", 38)
        for index in range(32):
            self.assertEqual(visible(after[index]), visible(rise[index]), f"wake[{index}] 必须与 rise-to-hand 一致")

        # 第 37..39 帧必须完成单源落臂修复，保真头部、小包面部与落脚，且半透明重影大幅下降、无断臂块
        arm_roi = (18, 96, 174, 164)
        head_box = (0, 0, 192, 95)
        pouch_face = (55, 142, 74, 156)
        feet_box = (0, 166, 192, 208)
        for index in (37, 38, 39):
            self.assertNotEqual(visible(before[index]), visible(after[index]), f"wake[{index}] 未更新")
            for protected in (head_box, pouch_face, feet_box):
                self.assertEqual(visible(before[index].crop(protected)), visible(after[index].crop(protected)), (index, protected))
            old_ghost = detached_semi_ghost_count(before[index], arm_roi)
            new_ghost = detached_semi_ghost_count(after[index], arm_roi)
            self.assertGreater(old_ghost, 300, f"原 wake[{index}] 应存在明显双臂残影基线")
            self.assertLessEqual(new_ghost, 5, f"wake[{index}] 远离主体半透明双臂残影应清零: {old_ghost} -> {new_ghost}")
            self.assertEqual(color_key_arm_components(after[index]), 1, f"wake[{index}] 1.965x 去色键出现分裂轮廓")

        # 验证第 36 -> 37 -> 38 -> 39 -> 40 帧外露手臂重心单调下落（平滑摆落而非硬切/双臂叠印），
        # 且越过水平位后翼展（37 -> 38 -> 39 -> 40）单调收拢贴近身侧
        arm_ys = []
        spans = []
        for index in (36, 37, 38, 39, 40):
            arr = np.asarray(after[index])[:, :, 3] >= 128
            # 仅统计肩外侧外露手臂区（避开躯干和小包）
            outer = arr[96:164, :].copy()
            outer[:, 55:138] = False
            ys = np.where(outer)[0] + 96
            self.assertGreater(len(ys), 20, f"wake[{index}] 外露手臂像素异常过少")
            arm_ys.append(float(ys.mean()))
            bbox = after[index].crop(arm_roi).getchannel("A").point(lambda a: 255 if a >= 128 else 0).getbbox()
            self.assertIsNotNone(bbox)
            spans.append(bbox[2] - bbox[0])
        self.assertEqual(arm_ys, sorted(arm_ys), f"wake[36..40] 手臂应单调下落: {arm_ys}")
        self.assertGreater(arm_ys[-1] - arm_ys[0], 22.0)
        self.assertEqual(spans[1:], sorted(spans[1:], reverse=True), f"wake[37..40] 落臂翼展应单调收拢: {spans}")
        self.assertGreater(spans[0] - spans[-1], 24)

    def test_belly_clips_eliminate_crossfade_double_contours_and_keep_seedance_peaks_and_seams(self):
        """验证护肚/挠肚三图集消除同侧前爪交叉淡化，保留 Seedance 圆爪峰值、小包、落脚与固定端点。"""
        before = {
            name: self._decode(name, old_file, count)
            for name, (_, old_file, count) in TARGETS.items()
            if name != "wake"
        }
        after = {
            name: self._decode(name, new_file, count)
            for name, (new_file, _, count) in TARGETS.items()
            if name != "wake"
        }

        # 固定端点与护肚 -> 偷看无缝衔接
        self.assertEqual(visible(after["act-tickle"][0]), self.idle_visible)
        self.assertEqual(visible(after["act-tickle"][-1]), self.idle_visible)
        self.assertEqual(visible(after["act-belly_guard"][0]), self.idle_visible)
        self.assertEqual(visible(after["act-belly_guard"][-1]), visible(after["act-belly_peek"][0]))
        self.assertEqual(visible(after["act-belly_peek"][-1]), self.idle_visible)

        # 未确认问题的帧与 motion.5 Seedance 峰值圆爪帧必须逐像素保持原样
        untouched = {
            "act-tickle": (*range(0, 13), *range(18, 50), *range(55, 66)),
            "act-belly_guard": (*range(0, 8), *range(11, 33)),
            "act-belly_peek": tuple(range(15, 27)),
        }
        for name, indices in untouched.items():
            for index in indices:
                self.assertEqual(visible(before[name][index]), visible(after[name][index]), f"{name}[{index}] 不应改动")

        # 全部帧均不得改动落脚（y >= 168）且 1.965x 去色键保持单一连通轮廓
        feet_box = (0, 168, 192, 208)
        idle_feet = visible(self.idle.crop(feet_box))
        for name, frames in after.items():
            for index, frame in enumerate(frames):
                self.assertEqual(visible(frame.crop(feet_box)), idle_feet, f"{name}[{index}] 落脚发生偏移")

        # 审查确认的双轮廓关键帧必须已修复，远离不透明边缘的半透明双轮廓重影大幅收敛，且去色键单连通不分裂
        arm_roi = (28, 100, 164, 168)
        confirmed = {
            "act-belly_peek": (10, 11, 12),
            "act-tickle": (16, 51, 52, 53),
            "act-belly_guard": (9, 10),
        }
        for name, indices in confirmed.items():
            for index in indices:
                self.assertNotEqual(visible(before[name][index]), visible(after[name][index]), f"{name}[{index}] 未更新")
                old_ghost = detached_semi_ghost_count(before[name][index], arm_roi)
                new_ghost = detached_semi_ghost_count(after[name][index], arm_roi)
                self.assertLessEqual(new_ghost, max(12, old_ghost), f"{name}[{index}] 外扩半透明残影超限: {old_ghost} -> {new_ghost}")
                self.assertEqual(color_key_arm_components(after[name][index]), 1, f"{name}[{index}] 去色键主体分裂")
        # 典型大面积交叉淡化帧（act-belly_peek[10..12] 与 act-tickle[53]）的外扩重影必须大幅消除
        for name, index in (("act-belly_peek", 10), ("act-belly_peek", 11), ("act-belly_peek", 12), ("act-tickle", 53)):
            old_ghost = detached_semi_ghost_count(before[name][index], arm_roi)
            new_ghost = detached_semi_ghost_count(after[name][index], arm_roi)
            self.assertLess(new_ghost, old_ghost * 0.35, f"{name}[{index}] 双臂外扩残影未有效消除: {old_ghost} -> {new_ghost}")

    def test_active_wake_and_rise_share_the_drag_takeover_frames(self):
        for index in range(32):
            with self.subTest(index=index):
                self.assertEqual(visible(self.library.frame("wake", index / FPS)),
                                 visible(self.library.frame("rise-to-hand", index / FPS)))

    def test_merged_manifest_and_fallback_work_through_clip_library_and_animator(self):
        """在临时合并视图中验证增量清单可被 ClipLibrary / SpriteAnimator 正常加载与回退。"""
        base_manifest = json.loads((CLIPS / "manifest.json").read_text(encoding="utf-8"))
        # 构造与 qa/wakebelly-manifest.json 一致的合并视图
        merged_clips = {
            name: {
                **base_manifest["clips"][name],
                "file": new_file,
                "frames": count,
                "fallback_file": old_file,
            }
            for name, (new_file, old_file, count) in TARGETS.items()
        }
        with tempfile.TemporaryDirectory() as directory:
            temp_root = Path(directory)
            temp_clips = temp_root / "clips"
            temp_clips.mkdir()
            manifest = {**base_manifest, "clips": {**base_manifest["clips"], **merged_clips}}
            (temp_clips / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
            # 复制本次涉及的新旧图集及衔接所需图集到临时目录验证加载与回退
            needed = {
                "sleep-loop.webp", "sleep-enter.webp", "rise-to-hand.webp",
                *(f for new_f, old_f, _ in TARGETS.values() for f in (new_f, old_f)),
            }
            for filename in needed:
                shutil.copyfile(CLIPS / filename, temp_clips / filename)

            lib = ClipLibrary(temp_clips)
            for name, (new_file, _, count) in TARGETS.items():
                expected = self._decode(name, new_file, count)
                self.assertEqual(lib.count(name), count)
                self.assertEqual(visible(lib.frame(name, 0)), visible(expected[0]))
                self.assertEqual(visible(lib.frame(name, (count - 1) / FPS)), visible(expected[-1]))

            # 缺失新图集时必须安全回退到 fallback_file 而不中断运行
            for name, (new_file, old_file, count) in TARGETS.items():
                (temp_clips / new_file).unlink()
                fallback_lib = ClipLibrary(temp_clips)
                probe_index = 38 if name == "wake" else 10
                with self.assertLogs("lulu_pet.clip_library", level="WARNING"):
                    recovered = fallback_lib.frame(name, probe_index / FPS)
                original = self._decode(name, old_file, count)
                self.assertEqual(visible(recovered), visible(original[probe_index]))
                self.assertEqual(recovered.info["lulu_frame"], (name, probe_index))

            # 验证 SpriteAnimator 在合并后的清单下保持原有动作时钟与首尾衔接
            paths = {p.name: sorted(p.glob("frame_*.png")) for p in ASSETS.iterdir()
                     if p.is_dir() and any(p.glob("frame_*.png"))}
            animator = SpriteAnimator(paths, 0)
            for name, spec in merged_clips.items():
                animator.clips.specs[name].update(spec)
                animator.clips.prepared.pop(name, None)
                animator.clips.cache.pop(name, None)
            sleeping = animator._dense_frame("sleep", 3.0)
            self.assertEqual(visible(animator._dense_frame("wake", 0.0)), visible(sleeping))
            self.assertEqual(animator._dense_frame("wake", 38 / FPS).info["lulu_frame"], ("wake", 38))
            self.assertEqual(visible(animator._dense_frame("wake", 1.6)), self.idle_visible)
            self.assertEqual(animator._dense_frame("tickle", 16 / FPS).info["lulu_frame"], ("act-tickle", 16))
            self.assertEqual(animator._dense_frame("belly_guard", 9 / FPS).info["lulu_frame"], ("act-belly_guard", 9))
            self.assertEqual(animator._dense_frame("belly_peek", 11 / FPS).info["lulu_frame"], ("act-belly_peek", 11))


if __name__ == "__main__":
    unittest.main()
