# PopClip extensions

Five PopClip extensions, each a `.popclipext` folder that installs by double-click: Seq Clip, Instagram Search, SoundCloud Search, ElevenLabs TTS and ElevenLabs TTS → iCloud. The repo is public, and the README is written for strangers installing them.

The check is `tools/test.sh`, about 5 seconds: shell syntax for every script, a parse of every config, then every script run with stand-ins for the network, clipboard and speakers. `tools/pre-push` is the fast part of it: Claude Code runs it before it finishes and biv-ship before every push.

PopClip runs a script with a bare PATH and passes the selection and options as `POPCLIP_TEXT` and `POPCLIP_OPTION_*`, so each script sets its own PATH; the TTS scripts already add the Apple silicon and Intel Homebrew paths.

API keys come only from each extension's PopClip option fields, or from `~/.config/tts` when that off-by-default option is on; never bundle, commit or default a key.

## Code Review Rules

For GitHub pull requests, read and apply [REVIEW.md](REVIEW.md) from the PR's base commit. If it is absent there, use the default review guidance.
