"""The ranges Camtrap DP gives to a place and to the angles of a camera — said once, here.

The models of pydantic (the records, the schemas of the API, the deployment) and the rules of the domain take them from here, so a range changes in one
place. Plain Python, standard library only.
"""
from typing import NamedTuple


class Range(NamedTuple):
    """From the least to the most a value can be, both included.

    Attributes:
        low: The least.
        high: The most.
    """

    low: int
    high: int

    def holds(self, value: float) -> bool:
        """Whether a value is in the range.

        Args:
            value: The value.

        Returns:
            True when it is neither under the least nor over the most.

        Examples:
            >>> TILT.holds(-90), TILT.holds(90.5)
            (True, False)
        """
        return self.low <= value <= self.high


LATITUDE = Range(-90, 90)     # WGS84 decimal degrees
LONGITUDE = Range(-180, 180)
TILT = Range(-90, 90)         # degrees: -90 facing down, 0 horizontal, 90 facing up
HEADING = Range(0, 360)       # degrees clockwise from north
