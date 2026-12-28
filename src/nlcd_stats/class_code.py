from enum import IntEnum


class ClassCode(IntEnum):
    """Base for a raster's class codes, each with its English name in `label`.

    Members are plain integers, so `raster == LandCover.OPEN_WATER` works, and
    `LandCover(11).label` looks up the name of a code read from the raster.
    """

    label: str

    def __new__(cls, code: int, label: str) -> "ClassCode":
        member = int.__new__(cls, code)
        member._value_ = code
        member.label = label
        return member
