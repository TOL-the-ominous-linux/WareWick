"""Resolution-independent overlay geometry helpers."""

from __future__ import annotations

from dataclasses import dataclass

__all__ = ["OverlayButton", "to_pixels", "normalize"]


@dataclass
class OverlayButton:
    button_id: str
    button_type: str
    key: str
    label: str
    x: float
    y: float
    w: float
    h: float
    enabled: bool = True

    @classmethod
    def from_dict(cls, data: dict) -> "OverlayButton":
        return cls(
            button_id=str(data.get("id", "button")),
            button_type=str(data.get("type", "tap")),
            key=str(data.get("key", "")),
            label=str(data.get("label", data.get("id", "button"))),
            x=float(data.get("x", 0.5)),
            y=float(data.get("y", 0.5)),
            w=float(data.get("w", 0.08)),
            h=float(data.get("h", 0.08)),
            enabled=bool(data.get("enabled", True)),
        )

    def as_dict(self) -> dict:
        return {
            "id": self.button_id,
            "type": self.button_type,
            "key": self.key,
            "label": self.label,
            "x": self.x,
            "y": self.y,
            "w": self.w,
            "h": self.h,
            "enabled": self.enabled,
        }


def to_pixels(button: OverlayButton, width: int, height: int) -> tuple[int, int, int, int]:
    return (
        round(button.x * width),
        round(button.y * height),
        round(button.w * width),
        round(button.h * height),
    )


def normalize(px: float, py: float, width: int, height: int) -> tuple[float, float]:
    return min(1.0, max(0.0, px / width)), min(1.0, max(0.0, py / height))
