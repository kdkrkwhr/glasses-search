"""Optional, local Windows speech. Only an explicit UI action starts a process."""

import os
import subprocess
import sys
from pathlib import Path
from time import monotonic

# Scripts are fixed. Untrusted text is passed only on stdin to Speak (plain text).
_SPEAK = r"""
$inputText = [IO.StreamReader]::new([Console]::OpenStandardInput(), [Text.Encoding]::UTF8).ReadToEnd()
$s = [System.Speech.Synthesis.SpeechSynthesizer]::new()
try {
    $voice = $s.GetInstalledVoices() | Where-Object {
        $_.Enabled -and $_.VoiceInfo.Culture.Name -eq 'ko-KR'
    } | Select-Object -First 1
    if ($voice) { $s.SelectVoice($voice.VoiceInfo.Name) }
    $s.Speak($inputText)
} finally { $s.Dispose() }
"""

_LISTEN = r"""
$installed = [System.Speech.Recognition.SpeechRecognitionEngine]::InstalledRecognizers()
$info = $installed | Where-Object { $_.Culture.Name -eq 'ko-KR' } | Select-Object -First 1
$words = [string[]]@('다음', '이전', '다음 출처', '이전 출처', '읽어 줘')
if (!$info) {
    $info = $installed | Where-Object { $_.Culture.Name -eq 'en-US' } | Select-Object -First 1
    $words = [string[]]@('next', 'previous', 'next source', 'previous source', 'read')
}
if (!$info) { exit 3 }
$engine = [System.Speech.Recognition.SpeechRecognitionEngine]::new($info)
try {
    $grammar = [System.Speech.Recognition.GrammarBuilder]::new()
    $grammar.Culture = $info.Culture
    $grammar.Append([System.Speech.Recognition.Choices]::new($words))
    $engine.LoadGrammar([System.Speech.Recognition.Grammar]::new($grammar))
    $engine.SetInputToDefaultAudioDevice()
    $result = $engine.Recognize([TimeSpan]::FromSeconds(4))
    if (!$result -or $result.Confidence -lt 0.65) { exit 2 }
    $index = [Array]::IndexOf($words, $result.Text)
    if ($index -lt 0) { exit 2 }
    exit (10 + $index)
} finally { $engine.Dispose() }
"""
_SETUP = "$ErrorActionPreference = 'Stop'; Add-Type -AssemblyName System.Speech\n"
COMMANDS = ("next", "previous", "next_source", "previous_source", "speak")
MESSAGES = {
    0: "",
    1: "음성 기능을 사용할 수 없습니다",
    2: "명령을 인식하지 못했습니다",
    3: "설치된 한국어·영어 인식기가 없습니다",
}


class Speech:
    def __init__(self):
        self.process = None

    def stop(self):
        if self.process is not None:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait()
            self.process = None

    def start(self, *, text: str = "", listen=False):
        self.stop()
        if sys.platform != "win32":
            raise OSError("Windows speech unavailable")
        # Keep the pipe write bounded even if a site sends many combining marks.
        data = b"" if listen else text.encode("utf-8")
        if len(data) > 4096:
            raise OSError("Speech input too long")
        exe = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
        self.listen = listen
        self.deadline = monotonic() + (10 if listen else 60)
        self.process = subprocess.Popen(
            [str(exe), "-NoProfile", "-NoLogo", "-NonInteractive", "-Command",
             _SETUP + (_LISTEN if listen else _SPEAK)],
            stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            with self.process.stdin as pipe:
                pipe.write(data)
        except OSError:
            self.stop()
            raise

    def poll(self):
        if self.process is None:
            return ""
        code = self.process.poll()
        if code is None and monotonic() < self.deadline:
            return None
        self.stop()
        if self.listen and code in range(10, 10 + len(COMMANDS)):
            return COMMANDS[code - 10]
        return MESSAGES.get(code, MESSAGES[1])
