"""Tests for the share agent (GitHub Gist upload)."""

import json
from unittest.mock import MagicMock, patch

import pytest

from agents.share import upload_report


def _make_response(payload, status=201):
    """建立一個可用於 with-statement 的 mock HTTP response。"""
    response = MagicMock()
    response.getcode.return_value = status
    response.read.return_value = json.dumps(payload).encode("utf-8")
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return response


def _request_body(mock_urlopen):
    """從被 patch 的 urlopen 呼叫中取出 request body dict。"""
    request = mock_urlopen.call_args[0][0]
    return json.loads(request.data.decode("utf-8"))


# 測試：帶 token 上傳成功，回傳欄位完整且 anonymous=False
def test_upload_success_with_token():
    payload = {
        "id": "abc123",
        "html_url": "https://gist.github.com/abc123",
        "created_at": "2026-07-26T12:00:00Z",
        "public": True,
    }
    with patch("agents.share.urlopen", return_value=_make_response(payload)) as mock_urlopen:
        result = upload_report("report content", token="ghp_xxx")

    assert set(result.keys()) == {"url", "gist_id", "created_at", "public", "anonymous"}
    assert result["url"] == "https://gist.github.com/abc123"
    assert result["gist_id"] == "abc123"
    assert result["created_at"] == "2026-07-26T12:00:00Z"
    assert result["public"] is True
    assert result["anonymous"] is False

    request = mock_urlopen.call_args[0][0]
    assert request.get_header("Authorization") == "Bearer ghp_xxx"


# 測試：匿名上傳成功，anonymous=True 且不帶 Authorization header
def test_upload_success_anonymous():
    payload = {
        "id": "def456",
        "html_url": "https://gist.github.com/def456",
        "created_at": "2026-07-26T12:00:00Z",
        "public": False,
    }
    with patch("agents.share.urlopen", return_value=_make_response(payload)) as mock_urlopen:
        result = upload_report("report content", public=False)

    assert result["anonymous"] is True
    assert result["public"] is False

    request = mock_urlopen.call_args[0][0]
    assert request.get_header("Authorization") is None


# 測試：GitHub 回傳 HTTP 422 時應拋出 RuntimeError 且訊息含狀態碼
def test_upload_http_error():
    from urllib.error import HTTPError

    fp = MagicMock()
    fp.read.return_value = b'{"message":"Validation Failed"}'
    error = HTTPError(
        url="https://api.github.com/gists",
        code=422,
        msg="Unprocessable Entity",
        hdrs={},
        fp=fp,
    )
    with patch("agents.share.urlopen", side_effect=error):
        with pytest.raises(RuntimeError, match="422"):
            upload_report("report content")


# 測試：不同 fmt 對應正確的 gist 檔案名稱
def test_filename_by_format():
    payload = {
        "id": "ghi789",
        "html_url": "https://gist.github.com/ghi789",
        "created_at": "2026-07-26T12:00:00Z",
        "public": True,
    }
    expected = [
        ("markdown", "spotlight-report.md"),
        ("pr", "spotlight-pr.md"),
        ("handoff", "spotlight-handoff.md"),
    ]
    for fmt, filename in expected:
        with patch("agents.share.urlopen", return_value=_make_response(payload)) as mock_urlopen:
            upload_report("content", fmt=fmt)
        body = _request_body(mock_urlopen)
        assert filename in body["files"]


# 測試：回傳 URL 不符合 gist 前綴時應拋出 RuntimeError
def test_invalid_url_raises():
    payload = {
        "id": "bad",
        "html_url": "https://example.com/bad",
        "created_at": "2026-07-26T12:00:00Z",
        "public": True,
    }
    with patch("agents.share.urlopen", return_value=_make_response(payload)):
        with pytest.raises(RuntimeError, match="Unexpected gist URL"):
            upload_report("content")
