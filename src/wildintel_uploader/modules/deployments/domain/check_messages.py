"""What the report and the seal say of an image that does not fit its deployment, in words a person reads (#300)."""
from __future__ import annotations

def camera_problem(detected: str, found: dict) -> str:
    """Why an image is taken as of another camera.

    Args:
        detected: What the image says, by the fields compared.
        found: What the check of the camera found: ``camera_by``, ``camera_expected`` and ``camera_label``.

    Returns:
        The sentence, with what the image says and what was expected; for a serial number, how to put it right.

    Examples:
        >>> camera_problem("3", {"camera_by": ["SerialNumber"], "camera_expected": {"SerialNumber": "BR5071"}, "camera_label": "20"})
        'the image says serial number 3, and camera 20 has serial number BR5071: if 3 is this camera, write it as its serial number (Settings › Entities › Cameras)'
        >>> camera_problem("Reconyx HC600", {"camera_by": [], "camera_expected": {"Model": "Browning BTC-8A"}})
        'the image says Reconyx HC600, and the deployment says Browning BTC-8A'
    """
    by, expected = found.get("camera_by") or [], found.get("camera_expected") or {}
    wanted = " ".join(str(v) for v in expected.values() if v)
    camera = f"camera {found['camera_label']}" if found.get("camera_label") else "the camera of the deployment"
    if len(by) == 1 and "serial" in by[0].lower():
        return (f"the image says serial number {detected}, and {camera} has serial number {wanted}: if {detected} is this camera, write it as "
                "its serial number (Settings › Entities › Cameras)")
    if by:
        return f"the image says {detected}, and {camera} is {wanted}"
    return f"the image says {detected}, and the deployment says {wanted}"
