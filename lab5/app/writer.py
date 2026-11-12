"""Dopisywanie słów do poematu. Brak stanu w pamięci - stan to ostatnia linia pliku."""
import os

WORDS_PER_LINE = 5


def poem_path() -> str:
    return os.environ.get("POEM_PATH", "/data/poem.txt")


def _read_last_line(path: str) -> str:
    """Ostatnia niepusta linia pliku (czyta tylko końcówkę pliku)."""
    with open(path, "rb") as f:
        f.seek(0, os.SEEK_END)
        pos = f.tell()
        buf = b""
        while pos > 0:
            step = min(256, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
            stripped = buf.rstrip(b"\r\n")
            if b"\n" in stripped:
                break
    return buf.rstrip(b"\r\n").rsplit(b"\n", 1)[-1].decode("utf-8")


def _strip_trailing_newlines(path: str) -> None:
    """Plik normalnie nie kończy się "\n"; napraw, jeśli ktoś go edytował ręcznie."""
    with open(path, "rb+") as f:
        data = f.read()
        stripped = data.rstrip(b"\r\n")
        if len(stripped) != len(data):
            f.truncate(len(stripped))


def append_word(word: str, path: str | None = None) -> None:
    """Dopisuje słowo: do ostatniej linii (<5 słów) albo w nowej linii.

    Stan = ostatnia linia pliku (nic nie trzymamy w pamięci). Plik nie kończy
    się znakiem nowej linii - separator dopisujemy przed słowem.
    """
    path = path or poem_path()
    prefix = ""
    if os.path.exists(path) and os.path.getsize(path) > 0:
        _strip_trailing_newlines(path)
        if os.path.getsize(path) > 0:
            count = len(_read_last_line(path).split())
            prefix = " " if count < WORDS_PER_LINE else "\n"
    with open(path, "a", encoding="utf-8") as f:
        f.write(prefix + word)
