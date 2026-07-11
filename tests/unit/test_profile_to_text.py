import pytest

from app.modules.resumes.tasks import _profile_to_text

def test_conversion():
    profile = {"summary": "Backend Developer", "titles": ["Engineer"], "skills": ["Python", "SQL"]}
    raw_text = "Should be ignored"

    result = _profile_to_text(profile, raw_text)

    assert result != raw_text
    assert "Backend Developer" in result
    assert "SQL" in result
    assert "Engineer" in result

def test_conversion_fallback():
    profile = {}
    raw_text = "raw resume text"

    result = _profile_to_text(profile, raw_text)

    assert result == "raw resume text"

def test_conversion_length():
    profile = {}
    raw_text = "x" * 5000

    result = _profile_to_text(profile, raw_text)

    assert len(result) == 4000

@pytest.mark.parametrize(
    "profile, present, absent",
    [
        # missing summary
        ({"titles": ["Engineer"], "skills": ["Python", "SQL"]}, ["Engineer", "SQL"], "Backend Dev"),
        # missing titles
        ({"summary": "Backend Dev", "skills": ["Python", "SQL"]}, ["Backend Dev", "SQL"], "Engineer"),
        # missing skills
        ({"summary": "Backend Dev", "titles": ["Engineer"]}, ["Backend Dev", "Engineer"], "Python"),
    ],
)
def test_partial_profile_keeps_present_fields(profile, present, absent):
    result = _profile_to_text(profile, "Should be ignored")

    for value in present:                 
        assert value in result
    assert absent not in result           
