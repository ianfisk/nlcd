from nlcd_stats.class_code import ClassCode


class Irrigation(ClassCode):
    """A LANID class code, with its English name in `label`."""

    NOT_IRRIGATED = 0, "Not irrigated"
    IRRIGATED = 1, "Irrigated"
