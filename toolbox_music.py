"""
Music marks, for the Subtitle Toolbox (v0.13, 29 Nov 2026).

Subtitles read off a disc's pictures (OCR) often have each ♪ as a J and a quote mark:
J'  J"  J "  (The Sapphires had about 460). This puts the ♪ back. It goes only by the
text: it doesn't listen for singing.
"""

import re

# A J standing alone with a quote mark. Not part of a word or a quoted letter ('J'), and
# not French (J'adore): nothing in small letters straight after.
MARK = re.compile(r"""(?<![A-Za-z0-9'"’“.])J ?(?:["'’”“]{1,2})(?![a-z])""")
ENOUGH = 3      # fewer than this in a file and it may not be music at all


def count(texts):
    """How many garbled music marks the lines have."""
    return sum(len(MARK.findall(t)) for t in texts)


def fix(text):
    """(the text with ♪ for each garbled mark, how many there were)."""
    new, found = MARK.subn("♪", text)
    if found:
        new = re.sub(r"♪(?=[A-Za-z0-9])", "♪ ", new)                    # "♪I." -> "♪ I."
        new = re.sub(r"(?m)♪\.(?=[ \t]*(?:</i>)?[ \t]*$)", "♪", new)    # the stray stop in  ♪.
    return new, found
