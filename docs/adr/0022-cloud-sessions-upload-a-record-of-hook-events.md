# Cloud sessions upload a record of hook events

From 2026-12-06 on, no craft session reached the transcript bucket. In a cloud project thread, Claude Code now runs the model outside the container. The hooks still run in the container, but their event has an empty `transcript_path`, and no transcript file exists there. The full transcript, with its token counts, is only on Anthropic's session service. A hook cannot read it, and Claude can read it only page by page through its own tools, which costs far too much for a whole ticket run.

So in a session without a transcript file, the upload hook keeps its own record of the main thread, in the transcript format: a `user` line per prompt (`UserPromptSubmit`), an `assistant` line per Skill call (`PostToolUse`), and a `system` line per `Stop` and `SessionEnd`. It uploads the record as the session transcript. The segment code runs on it unchanged, so a segment has its step, its ticket, and its times, but no tokens and no model.

A session that the hook cannot find a transcript for logs `skipped <id>: no transcript at <path>`, so the gap shows in the upload log. The nightly `craft uploads check` compares the day's `🤖 build:` comments in Linear with the build segments in the bucket, so the owner learns of a missing upload within a day.

We rejected stopping until a transcript source returns, because then the nightly check would report every cloud ticket run as missing, and Craft Console would show no work. When Claude Code writes a transcript file again, the hook uploads it as before, with its tokens.
