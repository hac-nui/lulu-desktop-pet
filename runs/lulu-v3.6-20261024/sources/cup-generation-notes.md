# Cup Story Keyframes

Mode: built-in ImageGen; no API-key CLI fallback or external paid service.
Reference: runs/lulu-v3.4-20261023/sources/drink-keyframes.png, inspected before generation.
Generated source copied to cup-story-keyframes.png without overwriting the V3.4 reference.

## Prompt

Create a new animation keyframe strip for the existing Lulu desktop pet, using the provided image ONLY as the exact character/style reference. One wide horizontal strip, exactly FOUR evenly spaced full-body poses, transparent background, no text, no divider, no ground shadow. Keep identical scale, camera, head size and planted feet on the same baseline in all four cells. Exact identity: soft yellow 3D capybara with large orange muzzle/cheeks, small black eyes, tiny orange with green leaf on head, orange shorts, diagonal pale-green strap from viewer-right shoulder to the small cream animal-face pouch on viewer-LEFT hip. Do not mirror pouch or strap. Both hands hold the same pale mint ceramic mug at lower chest, mug handle on viewer-right. Story is carefully straightening a wobbly mug, NOT drinking: 1) mug tilted about 12 degrees clockwise, eyes looking down noticing it, head and torso remain still; 2) hands adjust to straighten mug halfway, concentrated tiny closed mouth; 3) mug fully upright at lower chest, eyes still checking rim; 4) same upright mug and hand position, eyes look gently toward viewer with small pleased smile. No extra arms/fingers, no spills, no cup covering the face, no change in costume/material/light. Each cell must be a complete distinct pose with ample transparent margin between figures, consistent exact feet baseline. Preserve the friendly polished plush-like 3D look of the reference.

## Processing and Review

The existing normalize/planted/RIFE v4.6 pipeline produces a 72-frame, 30fps lossless atlas.
The first and last frames are the exact existing cup-hold anchor; no whole-body cross-fade is used.
The full contact sheet and all 72 face frames were inspected. No duplicated facial features observed.
The renderer replay is validated separately from generated-keyframe and interpolation checks.
