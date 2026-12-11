"""
Tests for extracting information out of GitHub URLs.
"""

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
import json

from github3.exceptions import ForbiddenError
import httpx
import pytest

from bowtie import _github
from bowtie._core import sortable_version_key
from bowtie._suite import hour_start, path_and_ref_from_gh_path


@pytest.mark.parametrize(
    "path, expected",
    [
        (
            "tree/main/tests/draft2020-12",
            ("tests/draft2020-12", "main"),
        ),
        (
            "tree/main/tests/draft2020-12/",
            ("tests/draft2020-12", "main"),
        ),
        (
            "blob/main/tests/draft2020-12/contains.json",
            ("tests/draft2020-12/contains.json", "main"),
        ),
        (
            "blob/branch/with/slashes/tests/draft2020-12/contains.json",
            ("tests/draft2020-12/contains.json", "branch/with/slashes"),
        ),
        (
            "blob/CASESENSITIVEBRANCH/tests/draft2020-12/contains.json",
            ("tests/draft2020-12/contains.json", "CASESENSITIVEBRANCH"),
        ),
        # this URL isn't real, in that you get tree/ not blob/,
        # but we can easily support it anyhow in case someone manually
        # edits the URL
        (
            "blob/main/tests/draft2020-12/",
            ("tests/draft2020-12", "main"),
        ),
        (
            "tree/main/annotations/tests/",
            ("annotations/tests", "main"),
        ),
        (
            "tree/main/annotations/tests/format.json",
            ("annotations/tests/format.json", "main"),
        ),
        (
            "tree/unify/validation/tests",
            ("validation/tests", "unify"),
        ),
        (
            "blob/unify/validation/tests/type.json",
            ("validation/tests/type.json", "unify"),
        ),
        (
            "tree/feature/tests/validation/tests/",
            ("validation/tests", "feature/tests"),
        ),
        (
            "tree/feature/tests/tests/draft2020-12/",
            ("tests/draft2020-12", "feature/tests"),
        ),
    ],
)
def test_path_and_ref(path, expected):
    assert path_and_ref_from_gh_path(path.split("/")) == expected


def test_hour_start():
    now = datetime.now(tz=UTC)
    start = hour_start()

    assert (start.minute, start.second, start.microsecond) == (0, 0, 0)
    assert start.tzinfo == UTC
    # The most recent hour boundary: at or before now, less than an hour ago.
    assert start <= now
    assert now - start < timedelta(hours=1)


def test_sortable_version_key_handles_mixed_segments():
    versions = ["0.9.13", "0.10.0", "0.9.13-0", "1.2.3"]
    assert sorted(versions, key=sortable_version_key, reverse=True) == [
        "1.2.3",
        "0.10.0",
        "0.9.13-0",
        "0.9.13",
    ]


def test_versions_of_local_matrix_versions(monkeypatch, tmp_path):
    impl_dir = tmp_path / "java-impl"
    impl_dir.mkdir()
    impl_dir.joinpath("matrix-versions.json").write_text(
        json.dumps(["1.2.0", "1.10.0", "1.2.0"]),
        encoding="utf-8",
    )
    monkeypatch.setattr(_github, "_IMPLEMENTATIONS_DIR", tmp_path)
    monkeypatch.setattr(
        _github,
        "_client",
        lambda: pytest.fail("Should not call GitHub for local harnesses"),
    )

    assert _github.fetch_versions_of("java-impl") == ["1.10.0", "1.2.0"]


def test_versions_of_local_without_matrix_versions(monkeypatch, tmp_path):
    (tmp_path / "python-impl").mkdir()
    monkeypatch.setattr(_github, "_IMPLEMENTATIONS_DIR", tmp_path)
    monkeypatch.setattr(
        _github,
        "_client",
        lambda: pytest.fail("Should not call GitHub for local harnesses"),
    )

    assert _github.fetch_versions_of("python-impl") == []


def test_versions_of_remote_harness_tags(monkeypatch, tmp_path):
    monkeypatch.setattr(_github, "_IMPLEMENTATIONS_DIR", tmp_path)

    class FakeRepo:
        def tags(self):
            return [
                SimpleNamespace(name="report"),
                SimpleNamespace(name="v0.1.0"),
                SimpleNamespace(name="harness-release-0.9.13"),
                SimpleNamespace(name="harness-release-0.9.13-0"),
                SimpleNamespace(name="harness-release-0.10.0"),
                SimpleNamespace(name="harness-release-0.9.13"),
            ]

    class FakeClient:
        def repository(self, org, name):
            assert (org, name) == ("bowtie-json-schema", "lua-jsonschema")
            return FakeRepo()

    monkeypatch.setattr(_github, "_client", FakeClient)

    assert _github.fetch_versions_of("lua-jsonschema") == [
        "0.10.0",
        "0.9.13-0",
        "0.9.13",
    ]


def test_versions_of_in_repo_matrix_from_github(monkeypatch, tmp_path):
    missing_dir = tmp_path / "nonexistent"
    monkeypatch.setattr(_github, "_IMPLEMENTATIONS_DIR", missing_dir)

    class FakeClient:
        def repository(self, org, name):
            return None

    monkeypatch.setattr(_github, "_client", FakeClient)

    requested: list[str] = []

    def fake_get(url: str, timeout: int):
        requested.append(url)
        return httpx.Response(
            200,
            json=["1.0.0", "2.1.0", "2.0.0"],
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(_github.httpx, "get", fake_get)

    assert _github.fetch_versions_of("java-json-schema") == [
        "2.1.0",
        "2.0.0",
        "1.0.0",
    ]
    assert requested == [
        "https://raw.githubusercontent.com/bowtie-json-schema/bowtie/refs/heads/main/implementations/java-json-schema/matrix-versions.json",
    ]


def test_versions_of_in_repo_missing_on_github(monkeypatch, tmp_path):
    monkeypatch.setattr(_github, "_IMPLEMENTATIONS_DIR", tmp_path / "none")

    class FakeClient:
        def repository(self, org, name):
            return None

    monkeypatch.setattr(_github, "_client", FakeClient)
    monkeypatch.setattr(
        _github.httpx,
        "get",
        lambda url, timeout: httpx.Response(
            404,
            request=httpx.Request("GET", url),
        ),
    )

    assert _github.fetch_versions_of("python-jsonschema") == []


def test_versions_of_rate_limit_raises_and_best_effort_falls_back(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(_github, "_IMPLEMENTATIONS_DIR", tmp_path)

    class FakeClient:
        def repository(self, org, name):
            resp = SimpleNamespace(status_code=403, json=dict)
            raise ForbiddenError(resp)

    monkeypatch.setattr(_github, "_client", FakeClient)

    with pytest.raises(_github.RateLimitExceeded):
        _github.fetch_versions_of("some-remote-harness")

    assert _github.versions_of("some-remote-harness") == []


def test_versions_of_http_error_raises_and_best_effort_falls_back(
    monkeypatch,
    tmp_path,
):
    monkeypatch.setattr(_github, "_IMPLEMENTATIONS_DIR", tmp_path / "none")

    class FakeClient:
        def repository(self, org, name):
            return None

    monkeypatch.setattr(_github, "_client", FakeClient)
    monkeypatch.setattr(
        _github.httpx,
        "get",
        lambda url, timeout: httpx.Response(
            500,
            request=httpx.Request("GET", url),
        ),
    )

    with pytest.raises(_github.GitHubUnavailable):
        _github.fetch_versions_of("java-json-schema")

    assert _github.versions_of("java-json-schema") == []


@pytest.mark.parametrize(
    "name",
    ["", ".", "..", "miniatures:always_invalid", r"foo\bar"],
)
def test_versions_of_ignores_invalid_names(name):
    assert _github.fetch_versions_of(name) == []
