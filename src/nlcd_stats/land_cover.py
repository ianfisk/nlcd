from enum import IntEnum


class LandCover(IntEnum):
    """An NLCD class code, with its English name in `label`.

    Members are plain integers, so `raster == LandCover.OPEN_WATER` works, and
    `LandCover(11).label` looks up the name of a code read from the raster.
    """

    label: str

    def __new__(cls, code: int, label: str) -> "LandCover":
        member = int.__new__(cls, code)
        member._value_ = code
        member.label = label
        return member

    OPEN_WATER = 11, "Open Water"
    PERENNIAL_ICE_SNOW = 12, "Perennial Ice/Snow"
    DEVELOPED_OPEN_SPACE = 21, "Developed, Open Space"
    DEVELOPED_LOW_INTENSITY = 22, "Developed, Low Intensity"
    DEVELOPED_MEDIUM_INTENSITY = 23, "Developed, Medium Intensity"
    DEVELOPED_HIGH_INTENSITY = 24, "Developed, High Intensity"
    BARREN_LAND = 31, "Barren Land (Rock/Sand/Clay)"
    DECIDUOUS_FOREST = 41, "Deciduous Forest"
    EVERGREEN_FOREST = 42, "Evergreen Forest"
    MIXED_FOREST = 43, "Mixed Forest"
    SHRUB_SCRUB = 52, "Shrub/Scrub"
    GRASSLAND_HERBACEOUS = 71, "Grassland/Herbaceous"
    PASTURE_HAY = 81, "Pasture/Hay"
    CULTIVATED_CROPS = 82, "Cultivated Crops"
    WOODY_WETLANDS = 90, "Woody Wetlands"
    EMERGENT_HERBACEOUS_WETLANDS = 95, "Emergent Herbaceous Wetlands"
