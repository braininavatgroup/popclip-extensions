#!/usr/bin/env python3
"""Runs each extension's script the way PopClip does and checks what it does.

PopClip starts a script with a bare PATH and passes the selection and options as
POPCLIP_TEXT and POPCLIP_OPTION_*. Every program that would reach the network,
the clipboard, the speakers or the screen is a stand-in that records its call,
so this is safe on a Mac in use, needs no API key and also runs on Linux. The
two search extensions have no script: PopClip fills in their URL itself.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FAKED = ("curl", "afplay", "osascript", "pbcopy", "ffmpeg")
ELEVENLABS = "https://api.elevenlabs.io/v1/text-to-speech/"
OPENAI = "https://api.openai.com/v1/audio/speech"

# Appends its name, arguments and input to $CALLS. As curl it also writes audio
# and answers with the status the test set for that provider.
STAND_IN = f"""#!{sys.executable}
import json, os, sys
name, args = os.path.basename(sys.argv[0]), sys.argv[1:]
call = {{"name": name, "args": args}}
if name == "pbcopy":
    call["input"] = sys.stdin.read()
if name == "afplay":
    call["input"] = open(args[0]).read()
if name == "ffmpeg":
    parts = [line.split("'")[1] for line in open(args[args.index("-i") + 1])]
    open(args[-1], "w").write("".join(open(part).read() for part in parts))
if name == "curl":
    url = next(arg for arg in args if arg.startswith("https://"))
    body = json.loads(args[args.index("-d") + 1])
    status = os.environ["OPENAI_STATUS" if "openai" in url else "ELEVENLABS_STATUS"]
    call.update(url=url, body=body)
    if status == "200":
        open(args[args.index("-o") + 1], "w").write("audio of " + body.get("text", body.get("input")))
    print(status, end="")
with open(os.environ["CALLS"], "a") as log:
    log.write(json.dumps(call) + "\\n")
"""


class Extensions(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.bin = self.home / "bin"
        self.bin.mkdir()
        for name in FAKED:
            (self.bin / name).write_text(STAND_IN)
            (self.bin / name).chmod(0o755)
        # The speech scripts put the real folders first on PATH, but a zsh
        # function wins over PATH, and zsh reads this file before the script.
        (self.home / ".zshenv").write_text("".join(f'{name}() {{ "{self.bin}/{name}" "$@" }}\n' for name in FAKED))

    def run_script(self, script, text, elevenlabs="200", openai="200", **options):
        env = {
            "HOME": str(self.home), "ZDOTDIR": str(self.home), "LANG": "en_US.UTF-8",
            "PATH": f"{self.bin}:/usr/bin:/bin", "CALLS": str(self.home / "calls"),
            "ELEVENLABS_STATUS": elevenlabs, "OPENAI_STATUS": openai, "POPCLIP_TEXT": text,
            **{f"POPCLIP_OPTION_{name.upper()}": value for name, value in options.items()},
        }
        path = ROOT / script
        shell = path.read_text().splitlines()[0].removeprefix("#!")
        result = subprocess.run([shell, path], env=env, capture_output=True, text=True, timeout=60)
        calls = self.home / "calls"
        self.calls = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
        return result

    def named(self, name):
        return [call for call in self.calls if call["name"] == name]


class SeqClip(Extensions):
    def test_each_value_is_copied_last_item_first(self):
        result = self.run_script("seq-clip.popclipext/seq-clip.sh",
                                 "1. **Name:** Jane\n2. City: Lisbon\n3. plain value\nsecond line")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call["input"] for call in self.named("pbcopy")], ["plain value\nsecond line", "Lisbon", "Jane"])
        self.assertIn("3 values pushed", result.stdout)

    def test_a_selection_with_no_list_leaves_the_clipboard_alone(self):
        result = self.run_script("seq-clip.popclipext/seq-clip.sh", "no list here")
        self.assertIn("No numbered items parsed", result.stdout)
        self.assertEqual(self.calls, [])


class Speech:
    """What both speech extensions share; each subclass names its script."""

    def test_the_options_reach_elevenlabs(self):
        result = self.run_script(self.script, 'Say "hi".', api_key="k1", voice_id="v1", model_id="m1",
                                 speed="1.1", stability="0.4", similarity="0.6", **self.options())
        self.assertEqual(result.returncode, 0, result.stderr)
        [request] = self.named("curl")
        self.assertEqual(request["url"], f"{ELEVENLABS}v1/stream")
        self.assertIn("xi-api-key: k1", request["args"])
        self.assertEqual((request["body"]["text"], request["body"]["model_id"]), ('Say "hi".', "m1"))
        self.assertEqual(request["body"]["voice_settings"], {"stability": 0.4, "similarity_boost": 0.6, "speed": 1.1})
        self.assertEqual(self.heard(), ['audio of Say "hi".'])

    def test_openai_answers_when_elevenlabs_fails(self):
        result = self.run_script(self.script, "Hello.", elevenlabs="401", api_key="k1", openai_api_key="k2", **self.options())
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual([call["url"].startswith(ELEVENLABS) for call in self.named("curl")], [True, False])
        self.assertEqual(self.named("curl")[1]["url"], OPENAI)
        self.assertEqual(self.heard(), ["audio of Hello."])

    def test_a_failed_request_says_so_and_produces_nothing(self):
        result = self.run_script(self.script, "Hello.", elevenlabs="401", api_key="k1", **self.options())
        self.assertEqual(result.returncode, 1)
        self.assertIn("Audio request failed", self.named("osascript")[0]["args"][1])
        self.assertEqual(self.heard(), [])

    def test_key_files_are_read_only_when_the_option_is_on(self):
        keys = self.home / ".config/tts"
        keys.mkdir(parents=True)
        (keys / "elevenlabs_api_key").write_text("from-file")
        result = self.run_script(self.script, "Hello.", **self.options())
        self.assertEqual(result.returncode, 1)
        self.assertIn("No API key set", self.named("osascript")[0]["args"][1])
        self.assertEqual(self.named("curl"), [])
        self.run_script(self.script, "Hello.", config_file_keys="1", **self.options())
        self.assertIn("xi-api-key: from-file", self.named("curl")[0]["args"])

    def test_long_text_is_split_at_a_sentence_end(self):
        text = "A short sentence. " * 600
        result = self.run_script(self.script, text, api_key="k1", **self.options())
        self.assertEqual(result.returncode, 0, result.stderr)
        parts = [call["body"]["text"] for call in self.named("curl")]
        self.assertEqual(len(parts), 2)
        self.assertEqual("".join(parts), text)
        self.assertLessEqual(len(parts[0]), 9500)
        self.assertTrue(parts[0].endswith("."))
        self.assertEqual("".join(self.heard()), "".join(f"audio of {part}" for part in parts))


class SpeechPlay(Speech, Extensions):
    script = "ElevenLabs-TTS-Play.popclipext/script.sh"

    def options(self):
        return {}

    def heard(self):
        return [call["input"] for call in self.named("afplay")]


class SpeechSave(Speech, Extensions):
    script = "ElevenLabs-TTS-Save.popclipext/script.sh"

    def options(self):
        return {"save_folder": "~/Saved Audio"}

    def heard(self):
        return [path.read_text() for path in (self.home / "Saved Audio").glob("*.mp3")]


if __name__ == "__main__":
    unittest.main()
