"""No speakers, microphones or child processes are used here."""
import unittest
from unittest.mock import patch

from glasses.speech import COMMANDS, MESSAGES, Speech


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.voice = Speech()
        for stub in (
            patch("glasses.speech.sys.platform", "win32"),
            patch.dict("os.environ", {"SystemRoot": "C:/Windows"}),
            patch("glasses.speech.subprocess.CREATE_NO_WINDOW", 0, create=True),
        ):
            stub.start()
            self.addCleanup(stub.stop)
        process = patch("glasses.speech.subprocess.Popen")
        self.launch = process.start()
        self.addCleanup(process.stop)
        self.child = self.launch.return_value
        self.child.poll.return_value = None

    def test_r10_untrusted_text_uses_only_plain_stdin(self):
        text = '<speak>안녕하세요</speak> "$env:PATH"'
        self.voice.start(text=text)
        args = self.launch.call_args.args[0]
        self.assertNotIn(text, " ".join(args))
        self.assertIn(".Speak($inputText)", args[-1])
        self.assertNotIn("AudioDevice", args[-1])
        self.child.stdin.__enter__.return_value.write.assert_called_once_with(text.encode())
        self.assertIsNone(self.voice.poll())
        self.voice.stop()
        self.child.kill.assert_called_once()
        self.child.wait.assert_called_once()

    def test_r10_listening_is_explicit_and_actions_are_allowlisted(self):
        self.launch.assert_not_called()
        for code, command in enumerate(COMMANDS, 10):
            self.voice.start(listen=True)
            self.assertIn("SetInputToDefaultAudioDevice", self.launch.call_args.args[0][-1])
            self.child.poll.return_value = code
            self.assertEqual(self.voice.poll(), command)
        for code in (1, 2, 3, 99):
            self.voice.start(listen=True)
            self.child.poll.return_value = code
            self.assertEqual(self.voice.poll(), MESSAGES.get(code, MESSAGES[1]))

    def test_r10_bound_input_and_timeout(self):
        with self.assertRaises(OSError):
            self.voice.start(text="가" * 2000)
        self.launch.assert_not_called()
        self.voice.start(listen=True)
        self.voice.deadline = 0
        self.assertEqual(self.voice.poll(), MESSAGES[1])
        self.child.kill.assert_called_once()

    def test_r10_other_platforms_do_not_launch_shells(self):
        with patch("glasses.speech.sys.platform", "linux"), self.assertRaises(OSError):
            self.voice.start(text="page")
        self.launch.assert_not_called()
