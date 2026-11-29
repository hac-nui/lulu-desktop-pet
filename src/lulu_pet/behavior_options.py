"""Explicit local behavior preferences, without inferred activity history."""

from dataclasses import dataclass, fields


ACTIVITY_LABELS = {"touch": "亲近互动", "tidy": "整理小物", "play": "橘子游戏",
                   "dance": "跳舞", "calm": "安静陪伴"}


@dataclass(frozen=True)
class BehaviorOptions:
    preferred: str = "auto"
    less: str = "none"
    reduced_motion: bool = False
    speech_enabled: bool = False

    def __post_init__(self):
        if self.preferred not in ("auto", *ACTIVITY_LABELS) or self.less not in ("none", *ACTIVITY_LABELS):
            raise ValueError("Unknown activity preference")
        if self.preferred == self.less:
            raise ValueError("An activity cannot be both preferred and less frequent")
        if type(self.reduced_motion) is not bool:
            raise ValueError("Reduced motion must be a boolean")
        if type(self.speech_enabled) is not bool:
            raise ValueError("Event speech must be a boolean")

    @classmethod
    def from_dict(cls, value):
        if value is None:
            return cls()
        if not isinstance(value, dict):
            raise ValueError("Behavior preferences must be an object")
        return cls(**{field.name: value[field.name] for field in fields(cls) if field.name in value})
