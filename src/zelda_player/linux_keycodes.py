"""
Linux input event codes for ydotool (Wayland keyboard simulation).

Reference: linux/input-event-codes.h
"""

YDOTOOL_KEY_CODES = {
    # Letters
    "a": 30, "b": 48, "c": 46, "d": 32, "e": 18, "f": 33, "g": 34,
    "h": 35, "i": 23, "j": 36, "k": 37, "l": 38, "m": 50, "n": 49,
    "o": 24, "p": 25, "q": 16, "r": 19, "s": 31, "t": 20, "u": 22,
    "v": 47, "w": 17, "x": 45, "y": 21, "z": 44,
    # Numbers
    "0": 11, "1": 2, "2": 3, "3": 4, "4": 5, "5": 6, "6": 7,
    "7": 8, "8": 9, "9": 10,
    # Navigation
    "up": 103, "down": 108, "left": 105, "right": 106,
    # Modifiers
    "rightshift": 54, "leftshift": 42,
    "rightctrl": 97, "leftctrl": 29,
    "rightalt": 100, "leftalt": 56,
    # Special keys
    "enter": 28, "return": 28,
    "tab": 15, "space": 57,
    "escape": 1,
    # Function keys
    "f1": 59, "f2": 60, "f3": 61, "f4": 62,
    "f5": 63, "f6": 64, "f7": 65, "f8": 66,
    "f9": 67, "f10": 68, "f11": 87, "f12": 88,
}
