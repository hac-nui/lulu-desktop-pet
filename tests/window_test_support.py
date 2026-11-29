import sys

from lulu_pet.window_styles import NOACTIVATE, TRANSPARENT, extended_style


def overlay_input_style(window):
    """Read the platform's native activation and click-through flags."""
    if sys.platform != "darwin":
        return extended_style(window)

    style = window.tk.call("::tk::unsupported::MacWindowStyle", "style", window)
    _, attributes = window.tk.splitlist(style)
    attributes = window.tk.splitlist(attributes)
    flags = 0
    if "ignoreClicks" in attributes:
        flags |= TRANSPARENT
    if "noActivates" in attributes:
        flags |= NOACTIVATE
    return flags
