"""Streaming sentence boundaries adapted from Open-LLM-VTuber v1.2.1.
Copyright (c) 2025 Yi-Ting Chiu. See LICENSE-Open-LLM-VTuber.txt.
"""
import re
from typing import Tuple

COMMAS = [
    ",",
    "،",
    "，",
    "、",
    "፣",
    "၊",
    ";",
    "΄",
    "‛",
    "।",
    "﹐",
    "꓾",
    "⹁",
    "︐",
    "﹑",
    "､",
    "،",
]

END_PUNCTUATIONS = [".", "!", "?", "。", "！", "？", "...", "。。。"]
ABBREVIATIONS = [
    "Mr.",
    "Mrs.",
    "Dr.",
    "Prof.",
    "Inc.",
    "Ltd.",
    "Jr.",
    "Sr.",
    "e.g.",
    "i.e.",
    "vs.",
    "St.",
    "Rd.",
    "Dr.",
]

def comma_splitter(text: str) -> Tuple[str, str]:
    """
    Process text and split it at the first comma.
    Returns the split text (including the comma) and the remaining text.

    Args:
        text: Text to split

    Returns:
        Tuple[str, str]: (split text with comma, remaining text)
    """
    if not text:
        return "", ""

    for comma in text:
        if comma in COMMAS:
            split_text = text.split(comma, 1)
            # Return first part with the comma
            return split_text[0].strip() + comma, split_text[1].strip()
    return text, ""


def boundary(buffer, first):
    """Return the next safe cut, keeping numeric separators and domains intact."""
    # One early clause, then full sentences. Avoid cutting a URL at a query string.
    first_clause = comma_splitter(buffer)[0] if first else ""
    for i, c in enumerate(buffer, 1):
        if c in "。！？；\n":
            return i
        if c == ".":
            if (i == len(buffer) or not buffer[i].isspace()
                    or buffer[:i].endswith(tuple(ABBREVIATIONS))):
                continue
            return i
        if c in "?!":
            if i == len(buffer) or not buffer[i].isspace():
                continue
            return i
        if i == len(first_clause) and i >= 4 and c in COMMAS and c != "、":
            if not re.search(r"(?:https?://|www\.)[^\s，。]+$", buffer[:i], re.I):
                if c != "," or not buffer[i-2].isdigit():
                    return i
    return 0

