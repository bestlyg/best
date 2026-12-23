"""The report reference link follows the checked-out repository, not its former upstream."""
from pathlib import Path
from unittest.mock import patch

import evaluation_display


def test_reference_url_uses_monorepo_origin_and_package_path():
    package = Path("/workspace/best/packages/memory")
    calls = iter(("/workspace/best\n", "git@github.com:bestlyg/best.git\n"))
    with patch.object(evaluation_display.subprocess, "check_output", side_effect=lambda *args, **kwargs: next(calls)):
        assert evaluation_display.reference_url("abc123", package=package) == (
            "https://github.com/bestlyg/best/blob/abc123/packages/memory/benchmarks/sota-reference.md"
        )


def test_reference_url_falls_back_for_non_git_checkout():
    with patch.object(evaluation_display.subprocess, "check_output", side_effect=FileNotFoundError):
        assert evaluation_display.reference_url("abc123", package=Path("/tmp/missing")) == (
            "https://github.com/bestlyg/best/blob/abc123/packages/memory/benchmarks/sota-reference.md"
        )


def test_reference_url_uses_gitlab_blob_route_for_standalone_checkout():
    package = Path("/workspace/best-memory")
    calls = [str(package), "git@gitlab.dipeak.com:bestlyg/best-memory.git"]
    with patch.object(evaluation_display.subprocess, "check_output", side_effect=calls):
        assert evaluation_display.reference_url("abc123", package=package) == (
            "https://gitlab.dipeak.com/bestlyg/best-memory/-/blob/abc123/benchmarks/sota-reference.md"
        )


def test_reference_url_omits_remote_credentials_and_query():
    package = Path("/workspace/best")
    calls = [str(package), "https://user:placeholder@github.com/owner/repo.git?token=placeholder#private"]
    with patch.object(evaluation_display.subprocess, "check_output", side_effect=calls):
        assert evaluation_display.reference_url("abc123", package=package) == (
            "https://github.com/owner/repo/blob/abc123/benchmarks/sota-reference.md"
        )
