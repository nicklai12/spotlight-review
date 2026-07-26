"""Share agent: upload a report to GitHub Gist using only the standard library."""

import json
from datetime import datetime, timezone
from urllib.error import HTTPError
from urllib.request import Request, urlopen


def upload_report(
    content: str,
    fmt: str = "markdown",
    public: bool = True,
    token: str | None = None,
) -> dict:
    """Upload a report to GitHub Gist.

    Args:
        content: The full report text to upload.
        fmt: Output format, used to decide the gist filename.
             "markdown" -> "spotlight-report.md"
             "pr"       -> "spotlight-pr.md"
             "handoff"  -> "spotlight-handoff.md"
        public: True for a public gist, False for a secret gist.
        token: GitHub personal access token with gist scope, or None for anonymous upload.

    Returns:
        A dict with keys: url, gist_id, created_at, public, anonymous.

    Raises:
        RuntimeError: If the upload fails or the returned URL is unexpected.
    """
    filenames = {
        "markdown": "spotlight-report.md",
        "pr": "spotlight-pr.md",
        "handoff": "spotlight-handoff.md",
    }
    filename = filenames.get(fmt, "spotlight-report.md")

    description = f"Spotlight Review Report — {datetime.now(timezone.utc).isoformat()}"

    payload = {
        "description": description,
        "public": public,
        "files": {filename: {"content": content}},
    }

    data = json.dumps(payload).encode("utf-8")
    headers = {
        "Accept": "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "spotlight-review",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token is not None:
        headers["Authorization"] = f"Bearer {token}"

    request = Request(
        "https://api.github.com/gists",
        data=data,
        headers=headers,
        method="POST",
    )

    try:
        with urlopen(request) as response:
            status = response.getcode()
            body = response.read().decode("utf-8")
    except HTTPError as exc:
        status = exc.code
        body = exc.read().decode("utf-8")
        raise RuntimeError(f"Gist upload failed with status {status}: {body}") from exc

    if status != 201:
        raise RuntimeError(f"Gist upload failed with status {status}: {body}")

    result = json.loads(body)

    url = result.get("html_url", "")
    if not url.startswith("https://gist.github.com/"):
        raise RuntimeError(f"Unexpected gist URL returned by GitHub: {url}")

    return {
        "url": url,
        "gist_id": result.get("id", ""),
        "created_at": result.get("created_at", ""),
        "public": result.get("public", public),
        "anonymous": token is None,
    }
