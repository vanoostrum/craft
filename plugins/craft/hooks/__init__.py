# Copyright (C) 2026 Theo van Oostrum
"""The hook scripts of the craft plugin, and the modules they share.

Claude Code runs each hook as a standalone file, so a hook imports
`transcript_lines` and `transcript_segments` from its own folder by bare name.
"""
