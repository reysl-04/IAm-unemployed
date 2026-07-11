from datetime import datetime, timezone   
from types import SimpleNamespace        

import pytest                            
from fastapi import HTTPException       

from app.modules.jobs.services import _decode_cursor, _encode_cursor


def test_cursor_round_trips():
    job = SimpleNamespace(
        last_seen_at=datetime(2026, 7, 8, 10, 7, 0, tzinfo=timezone.utc),
        id=42,
    )

    token = _encode_cursor(job) # type: ignore           
    last_seen_at, job_id = _decode_cursor(token) 

    assert last_seen_at == job.last_seen_at
    assert job_id == job.id


def test_decode_cursor_rejects_garbage():
    with pytest.raises(HTTPException) as exc_info:
        _decode_cursor("this-is-not-a-valid-cursor!!!")

    assert exc_info.value.status_code == 400


def test_decode_cursor_rejects_valid_base64_with_bad_contents():
    import base64
    import json

    bad_token = base64.urlsafe_b64encode(
        json.dumps(["not-a-date", "x"]).encode()
    ).decode()

    with pytest.raises(HTTPException) as exc_info:
        _decode_cursor(bad_token)

    assert exc_info.value.status_code == 400
