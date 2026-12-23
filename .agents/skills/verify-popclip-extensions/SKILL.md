---
name: verify-popclip-extensions
description: Prove a PopClip extension in this repository works, without touching the Mac's clipboard, speakers or PopClip. Use before opening a pull request or when asked whether an extension works.
---

# Verify the PopClip extensions

Run from the repository root, in order, and stop at the first failure.

| Step | Command | Proves |
|---|---|---|
| 1. Fast check | `tools/pre-push` | The silent-default lint, shell syntax for every script, and a parse of every config, in under a second. Claude Code runs it before it finishes, and biv-ship before a push |
| 2. The scripts | `tools/test.sh` | Step 1, then `tools/test_extensions.py` runs each script as PopClip does, in about 5 seconds: Seq Clip copies a list last item first; both speech extensions send the chosen voice and settings, split long text, fall back to OpenAI, read key files only when told to, and report a failure |

Step 2 is safe on a Mac in use. `curl`, `pbcopy`, `afplay`, `osascript` and
`ffmpeg` are stand-ins that record what they were asked to do, so nothing
reaches the clipboard, the speakers or a speech provider, and no key is needed.
A script that calls another program that touches the Mac or the network needs a
stand-in in that file first.

Instagram Search and SoundCloud Search have no script to run: PopClip fills in
the URL from `Config.json`.

What no step proves: PopClip installing an extension, its buttons and options,
the search pages, and real speech from a provider. Those need PopClip and a paid
request, so record them as unverified. Never install an extension in PopClip on
a Mac in use, or send a real speech request, to find out.

Put the command, its result and the commit on the issue.
