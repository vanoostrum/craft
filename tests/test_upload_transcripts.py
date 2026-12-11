# Copyright (C) 2026 Theo van Oostrum
"""The upload hook copies a session's transcripts to Google Cloud Storage.

A fake `gcloud` on `PATH` stands in for Google Cloud. Its `storage rsync`
copies the folder into a local "bucket" folder, so the tests can read what
would land in the bucket. The tests of the steps and tickets of a segment are in
`test_transcript_steps.py`, and those of its other fields in
`test_segment_fields.py`.
"""

import base64
import gzip
import json
import time
from pathlib import Path

import pytest

from tests.skill_text import CI, ROOT, VERIFY_SKILL
from tests.transcripts import (
    BUCKET,
    HOOK,
    KEY,
    OPUS,
    SECRET,
    SESSION,
    configured_env,
    fake_env,
    gcloud_calls,
    git_repo,
    hook_commands,
    in_dir,
    metadata,
    reply,
    run_hook,
    session_folder,
    skill_block,
    upload_log,
    versioned_env,
    wait_for_uploads,
    write_jsonl,
)


def uploaded_folder(tmp_path: Path, project: Path, transcript: Path) -> Path:
    """Run the hook on the build session, and return its folder in the bucket."""
    run_hook(configured_env(tmp_path), transcript, project)
    wait_for_uploads(tmp_path, 1)
    return session_folder(tmp_path)


def test_redacts_the_session_transcript(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """The bucket gets the gzipped main transcript, with secrets redacted."""
    folder = uploaded_folder(tmp_path, project, transcript)
    main = gzip.decompress((folder / "session.jsonl.gz").read_bytes()).decode()

    # The lines before the first step are there too.
    assert "key [redacted:OPENAI_API_KEY]" in main
    assert SECRET not in main
    assert "token proxy-injected" in main


def test_uploads_the_subagent_transcript(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """The bucket gets each subagent transcript, gzipped, with its bytes kept."""
    folder = uploaded_folder(tmp_path, project, transcript)
    subagent = gzip.decompress(
        (folder / "subagents" / "agent-a1.jsonl.gz").read_bytes()
    )

    original = transcript.parent / SESSION / "subagents" / "agent-a1.jsonl"
    assert subagent == original.read_bytes()


def test_uploads_the_subagent_meta_file(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """The bucket gets the meta file of a subagent, gzipped."""
    folder = uploaded_folder(tmp_path, project, transcript)
    meta = folder / "subagents" / "agent-a1.meta.json.gz"

    assert gzip.decompress(meta.read_bytes()) == b'{"agentType": "general"}'


def test_metadata_names_the_session(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """`metadata.json` names the repo, branch, session, tickets, and hook event."""
    uploaded_folder(tmp_path, project, transcript)
    data = metadata(tmp_path)

    assert {key: data[key] for key in KEYS} == {
        "repo": "vanoostrum/librag",
        "branch": "librag-12/version-endpoint",
        "session_id": SESSION,
        "tickets": ["LIBRAG-12"],
        "event": "Stop",
    }


KEYS = ("repo", "branch", "session_id", "tickets", "event")


@pytest.mark.parametrize(
    "origin",
    [
        "https://github.com/vanoostrum/craft.git",
        "https://github.com/vanoostrum/craft",
        "git@github.com:vanoostrum/craft.git",
        "ssh://git@github.com/vanoostrum/craft.git",
        "http://local_proxy@127.0.0.1:41463/git/vanoostrum/craft",
        "https://user:ghp_token123@github.com:8443/vanoostrum/craft.git",
    ],
)
def test_folder_is_named_after_the_origin_remote(
    tmp_path: Path, outside: Path, origin: str
) -> None:
    """The folder is `<owner>/<repo>` from the `origin` URL, for HTTPS and SSH."""
    repo = git_repo(tmp_path / "work" / "craft-clone", "craft-7/x", origin)
    session = tmp_path / "s.jsonl"
    write_jsonl(
        session, [in_dir(repo, reply(1, "m1", OPUS, 9, skill_block("craft:spec")))]
    )
    run_hook(configured_env(tmp_path), session, outside)
    wait_for_uploads(tmp_path, 1)

    data = metadata(tmp_path, "vanoostrum/craft")
    assert data["repo"] == "vanoostrum/craft"
    assert data["branch"] == "craft-7/x"
    assert data["segments"][0]["ticket"] == "CRAFT-7"


def test_first_repo_with_an_origin_wins(
    tmp_path: Path, project: Path, outside: Path
) -> None:
    """Directories outside a repo, or in a repo without `origin`, are skipped."""
    local = git_repo(tmp_path / "local", "main", None)
    other = git_repo(tmp_path / "other", "main", "git@github.com:someone/other.git")
    session = tmp_path / "s.jsonl"
    write_jsonl(
        session,
        [
            in_dir(outside, reply(1, "m1", OPUS, 9, skill_block("craft:build"))),
            in_dir(local, reply(2, "m2", OPUS, 9)),
            in_dir(project, reply(3, "m3", OPUS, 9)),
            in_dir(other, reply(4, "m4", OPUS, 9)),
        ],
    )
    run_hook(configured_env(tmp_path), session, other)
    wait_for_uploads(tmp_path, 1)

    assert metadata(tmp_path)["repo"] == "vanoostrum/librag"


@pytest.mark.parametrize(
    "origin",
    [
        None,
        "https://example.com/craft.git",
        "https://host:8443/craft.git",
        "https://user:ghp_token123@github.com/craft.git",
        "git@github.com:craft.git",
    ],
)
def test_session_without_a_repo_goes_to_no_repo(
    tmp_path: Path, outside: Path, origin: str | None
) -> None:
    """Without a repo whose `origin` has an owner and a name, the folder is no-repo."""
    repo = git_repo(tmp_path / "solo", "craft-3/y", origin)
    session = tmp_path / "s.jsonl"
    write_jsonl(
        session,
        [
            in_dir(
                outside, reply(1, "m1", OPUS, 9, skill_block("craft:plan", "CRAFT-3"))
            ),
            in_dir(repo, reply(2, "m2", OPUS, 9)),
        ],
    )
    run_hook(configured_env(tmp_path), session, repo)
    wait_for_uploads(tmp_path, 1)

    data = metadata(tmp_path, "no-repo")
    assert data["repo"] == "no-repo"
    assert data["branch"] == ""
    assert data["tickets"] == ["CRAFT-3"]


def test_skips_a_stop_soon_after_an_upload(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """A Stop within the interval does not upload; a SubagentStop does."""
    env = configured_env(tmp_path)
    run_hook(env, transcript, project)
    wait_for_uploads(tmp_path, 1)

    run_hook(env, transcript, project, "Stop")
    run_hook(env, transcript, project, "SubagentStop")
    wait_for_uploads(tmp_path, 2)
    time.sleep(1)

    uploads = upload_log(tmp_path).count(" uploaded ")
    assert uploads == len(["first Stop", "SubagentStop"])
    assert metadata(tmp_path)["event"] == "SubagentStop"


def test_stop_uploads_again_after_the_interval(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """With an interval of 0, every Stop uploads."""
    env = versioned_env(tmp_path)
    run_hook(env, transcript, project)
    wait_for_uploads(tmp_path, 1)
    run_hook(env, transcript, project)
    wait_for_uploads(tmp_path, 2)


def test_unchanged_files_keep_the_same_bytes(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """Two uploads of an unchanged transcript write identical gzip files."""
    env = configured_env(tmp_path)
    run_hook(env, transcript, project, "SubagentStop")
    wait_for_uploads(tmp_path, 1)
    first = (session_folder(tmp_path) / "session.jsonl.gz").read_bytes()
    time.sleep(1.1)
    run_hook(env, transcript, project, "SubagentStop")
    wait_for_uploads(tmp_path, 2)

    assert (session_folder(tmp_path) / "session.jsonl.gz").read_bytes() == first


def test_accepts_a_base64_key(tmp_path: Path, project: Path, transcript: Path) -> None:
    """The key can be base64, which fits in a one-line environment variable."""
    key = base64.b64encode(json.dumps(KEY).encode()).decode()
    run_hook(configured_env(tmp_path, key), transcript, project)
    wait_for_uploads(tmp_path, 1)

    assert any(
        call.startswith("auth activate-service-account")
        for call in gcloud_calls(tmp_path)
    )


def test_ignores_the_sandbox_access_token(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """The upload runs as the service account, not with the sandbox token."""
    run_hook(configured_env(tmp_path), transcript, project)
    wait_for_uploads(tmp_path, 1)

    log = gcloud_calls(tmp_path)
    assert log
    assert all(line.endswith("token=none") for line in log)


def test_uses_the_proxy_token_without_a_key(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """In a cloud session without a key, gcloud uses the token the proxy adds."""
    env = fake_env(tmp_path, CRAFT_GCS_BUCKET=BUCKET)
    run_hook(env, transcript, project)
    wait_for_uploads(tmp_path, 1)

    log = gcloud_calls(tmp_path)
    assert len(log) == 1
    assert log[0].startswith("storage rsync ")
    assert log[0].endswith("token=proxy-injected")
    assert (session_folder(tmp_path) / "metadata.json").is_file()


def test_does_nothing_without_a_way_to_sign_in(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """With a bucket but no key and no proxy token, the hook calls no Google tool."""
    env = fake_env(tmp_path, CRAFT_GCS_BUCKET=BUCKET)
    del env["CLOUDSDK_AUTH_ACCESS_TOKEN"]
    run_hook(env, transcript, project)
    time.sleep(1)

    assert gcloud_calls(tmp_path) == []


def test_does_nothing_without_a_bucket(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """Without the environment variables, the hook calls no Google tool."""
    run_hook(fake_env(tmp_path), transcript, project)
    time.sleep(1)

    assert gcloud_calls(tmp_path) == []


def test_ignores_the_old_variable_names(
    tmp_path: Path, project: Path, transcript: Path
) -> None:
    """The names from before craft 2.0 no longer configure the upload.

    A second run with the new names uploads, so a background upload from the
    first run would have finished and shown up in the log by then.
    """
    old = fake_env(
        tmp_path,
        SOUS_GCS_BUCKET=BUCKET,
        SOUS_GCS_KEY=json.dumps(KEY),
        SOUS_GCS_STOP_INTERVAL="0",
    )
    run_hook(old, transcript, project, "SessionEnd")
    time.sleep(1)
    run_hook(configured_env(tmp_path), transcript, project, "SessionEnd")
    wait_for_uploads(tmp_path, 1)
    time.sleep(1)

    assert upload_log(tmp_path).count(" uploaded ") == 1
    rsyncs = [call for call in gcloud_calls(tmp_path) if "storage rsync" in call]
    assert len(rsyncs) == 1


@pytest.mark.parametrize("event", ["Stop", "SubagentStop", "SessionEnd"])
def test_plugin_runs_the_hook(event: str) -> None:
    """Claude Code runs the hook after each turn, each subagent, and at the end."""
    commands = " ".join(hook_commands(event))
    assert '"${CLAUDE_PLUGIN_ROOT}/hooks/upload_transcripts.py"' in commands


@pytest.mark.parametrize(
    "path",
    [
        HOOK,
        CI,
        ROOT / VERIFY_SKILL,
    ],
)
def test_old_names_are_gone(path: Path) -> None:
    """The hook, CI, and the verify skill no longer name the old variables or steps."""
    text = path.read_text(encoding="utf-8")
    assert "SOUS_GCS" not in text
    assert "sous:" not in text
