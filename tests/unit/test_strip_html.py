from app.modules.jobs.tasks.tasks import _strip_html


def test_strips_tags():
    result = _strip_html("<p>Hello</p>")

    assert "Hello" in result 
    assert "<" not in result    


def test_plain_text_unchanged():
    result = _strip_html("just plain text")

    assert result == "just plain text"


def test_removes_tag_with_attributes():
    result = _strip_html('<a href="https://www.google.com">click</a>')

    assert "click" in result
    assert "<" not in result
    assert "https://www.google.com" not in result 


def test_empty_string():
    assert _strip_html("") == ""
