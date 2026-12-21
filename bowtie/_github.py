"""
Bowtie's runtime interactions with the GitHub API.

All of Bowtie's runtime GitHub access -- discovering an implementation's
published versions, fetching the test suite, reading commit metadata -- goes
through here, so that ``github3.py`` (which ships no type stubs, and whose
public API didn't cover listing container versions without a private method)
stays confined to a single module behind a small, typed interface.

The build-time hook (``hatch_build.py``) deliberately talks to GitHub on its
own: it must not import the package it is building.
"""

from __future__ import annotations

from http import HTTPStatus
from io import BytesIO
from pathlib import Path
from typing import TYPE_CHECKING, Any
import json
import os

from url import URL
import httpx

from bowtie import ORG_NAME
from bowtie._core import sortable_version_key

if TYPE_CHECKING:
    from datetime import datetime

#: The git tag prefix each harness repository uses to mark a released version.
HARNESS_RELEASE_TAG = "harness-release-"

_RAW_GITHUB = URL.parse("https://raw.githubusercontent.com")
_IMPLEMENTATIONS_DIR = Path(__file__).parent.parent / "implementations"


class GitHubUnavailable(Exception):
    """
    GitHub could not be reached or rejected a request.
    """


class RateLimitExceeded(GitHubUnavailable):
    """
    GitHub's API rate limit was exceeded.
    """


def _client() -> Any:
    """
    A GitHub client, authenticated from ``$GITHUB_TOKEN`` when one is set.

    Authenticating (even with the automatic token in CI) lifts the API rate
    limit well above the anonymous one, which matters when a single run touches
    many repositories.
    """
    from github3 import (  # type: ignore[reportMissingTypeStubs]  # noqa: PLC0415
        GitHub,
    )

    return GitHub(token=os.environ.get("GITHUB_TOKEN", ""))


def _matrix_versions_from_github(
    name: str,
    organization: str = ORG_NAME,
) -> list[str]:
    """
    Fetch ``matrix-versions.json`` for an in-repo harness from GitHub.
    """
    url = (
        _RAW_GITHUB
        / organization
        / "bowtie"
        / "refs"
        / "heads"
        / "main"
        / "implementations"
        / name
        / "matrix-versions.json"
    )
    try:
        response = httpx.get(str(url), timeout=10)
    except httpx.HTTPError as err:
        raise GitHubUnavailable(str(err)) from err

    if response.status_code == HTTPStatus.NOT_FOUND:
        return []
    if response.is_error:
        raise GitHubUnavailable(
            f"GitHub returned HTTP {response.status_code} for {url}.",
        )
    versions: list[str] = response.json()
    return sorted(set(versions), key=sortable_version_key, reverse=True)


def fetch_versions_of(
    name: str,
    organization: str = ORG_NAME,
) -> list[str]:
    """
    Discover the published versions of an implementation.

    For an in-repo harness (when running from a checkout, or via
    ``matrix-versions.json`` on GitHub), returns its matrix versions.
    Otherwise reads ``harness-release-*`` tags from the harness's repository.

    Raises `RateLimitExceeded` or `GitHubUnavailable` if GitHub rejects or
    fails the request.
    """
    if not name or ":" in name or "\\" in name or name in {".", ".."}:
        return []

    if "/" in name:
        owner, _, repo_name = name.partition("/")
    else:
        owner, repo_name = organization, name
        if _IMPLEMENTATIONS_DIR.is_dir():
            local_dir = _IMPLEMENTATIONS_DIR / name
            if local_dir.is_dir():
                versions_file = local_dir / "matrix-versions.json"
                if not versions_file.is_file():
                    return []
                versions: list[str] = json.loads(
                    versions_file.read_text(encoding="utf-8"),
                )
                return sorted(
                    set(versions),
                    key=sortable_version_key,
                    reverse=True,
                )

    from github3.exceptions import (  # type: ignore[reportMissingTypeStubs]  # noqa: PLC0415
        ForbiddenError,
        GitHubError,
    )

    try:
        repository = _client().repository(owner, repo_name)
        tags = [] if repository is None else list(repository.tags())
    except ForbiddenError as err:
        raise RateLimitExceeded(str(err)) from err
    except GitHubError as err:
        raise GitHubUnavailable(str(err)) from err
    except OSError as err:
        raise GitHubUnavailable(str(err)) from err

    if repository is None:
        if "/" in name:
            return []
        return _matrix_versions_from_github(name, organization=organization)

    found = {
        tag.name.removeprefix(HARNESS_RELEASE_TAG)
        for tag in tags
        if tag.name.startswith(HARNESS_RELEASE_TAG)
    }
    return sorted(found, key=sortable_version_key, reverse=True)


def versions_of(name: str, organization: str = ORG_NAME) -> list[str]:
    """
    The published versions of an implementation.

    Best-effort: an empty list is returned when the harness has no such
    repository, tags, or ``matrix-versions.json``, or when GitHub can't be
    reached -- callers then fall back to just the current image, so version
    discovery is never fatal.
    """
    try:
        return fetch_versions_of(name, organization=organization)
    except Exception:  # noqa: BLE001
        return []


def latest_commit_before(
    owner: str,
    name: str,
    branch: str,
    when: datetime,
) -> str | None:
    """
    The newest commit on ``branch`` of ``owner/name`` at or before ``when``.

    Returns ``None`` when there is no such commit.
    """
    commits = (
        _client()
        .repository(owner, name)
        .commits(
            sha=branch,
            until=when,
            number=1,
        )
    )
    commit = next(iter(commits), None)
    return None if commit is None else commit.sha


def download_tree(
    owner: str,
    name: str,
    ref: str,
) -> tuple[BytesIO, dict[str, Any]] | None:
    """
    Download ``owner/name`` at ``ref`` as a zipball, with run metadata.

    Returns the zipball (seeked to its start) alongside metadata recording the
    exact commit the ref resolved to, or ``None`` if the archive could not be
    fetched.
    """
    repository = _client().repository(owner, name)

    data = BytesIO()
    data.name = ""
    if not repository.archive(format="zipball", path=data, ref=ref):
        return None
    data.seek(0)
    return data, _commit_metadata(repository, ref)


def _commit_metadata(repository: Any, ref: str) -> dict[str, Any]:
    """Run metadata recording the exact commit a suite ``ref`` resolves to."""
    from github3.exceptions import (  # type: ignore[reportMissingTypeStubs]  # noqa: PLC0415
        NotFoundError,
    )

    try:
        commit = repository.commit(ref)
    except NotFoundError:
        info: Any = ref
    else:
        # TODO: Make this the tree URL maybe, but tree(...) doesn't come with
        #       an html_url.
        info = {"text": commit.sha[:7], "href": commit.html_url}
    return {"Commit": info}
