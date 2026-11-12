from app.tasks import write_word
from app.writer import append_word


def add(path, *words):
    for w in words:
        append_word(w, str(path))
    return path.read_text(encoding="utf-8")


def test_empty_file(tmp_path):
    p = tmp_path / "poem.txt"
    p.write_text("")
    assert add(p, "a") == "a"


def test_missing_file_is_created(tmp_path):
    assert add(tmp_path / "poem.txt", "a") == "a"


def test_five_words_per_line(tmp_path):
    p = tmp_path / "poem.txt"
    assert add(p, *"a b c d e f g h i j k".split()) == "a b c d e\nf g h i j\nk"


def test_continues_partial_last_line_after_restart(tmp_path):
    p = tmp_path / "poem.txt"
    p.write_text("a b c d e\nf g", encoding="utf-8")
    assert add(p, "h", "i", "j", "k") == "a b c d e\nf g h i j\nk"


def test_full_last_line_starts_new_line(tmp_path):
    p = tmp_path / "poem.txt"
    p.write_text("a b c d e", encoding="utf-8")
    assert add(p, "f") == "a b c d e\nf"


def test_trailing_newline_is_tolerated(tmp_path):
    p = tmp_path / "poem.txt"
    p.write_text("a b\n", encoding="utf-8")
    assert add(p, "c") == "a b c"


def test_utf8_words(tmp_path):
    p = tmp_path / "poem.txt"
    assert add(p, "zażółć", "gęślą", "jaźń") == "zażółć gęślą jaźń"


def test_celery_task_uses_poem_path(tmp_path, monkeypatch):
    p = tmp_path / "poem.txt"
    monkeypatch.setenv("POEM_PATH", str(p))
    assert write_word.run("x") is None
    write_word.run("y")
    assert p.read_text() == "x y"
