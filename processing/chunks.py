import re


WINDOW_WORDS = 350
OVERLAP_WORDS = 40


def split_page(text):
    words = list(re.finditer(r"\S+", text))
    step = WINDOW_WORDS - OVERLAP_WORDS
    for start in range(0, len(words), step):
        stop = min(start + WINDOW_WORDS, len(words))
        yield text[words[start].start():words[stop - 1].end()]
        if stop == len(words):
            break
