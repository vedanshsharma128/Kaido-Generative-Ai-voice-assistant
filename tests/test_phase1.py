"""Run with: .venv\\Scripts\\python.exe -m unittest discover -s tests -v

Nothing here speaks, listens, launches programs or shuts anything down.
"""
import os
import sqlite3
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import ollama

from engine import command, db, features, intents


class Intents(unittest.TestCase):
    def check(self, text, intent, **args):
        self.assertEqual(intents.parse(text), (intent, args), text)

    def test_typed_and_spoken_forms(self):
        self.check("Open Notepad.", "open", name="notepad")
        self.check("Hey Kaido, can you open the YouTube please?", "open", name="youtube")
        self.check("Take Screenshot", "screenshot")
        self.check("What's the time?", "time")
        self.check("Play Believer on YouTube", "youtube", term="believer")
        self.check("Shut down the system.", "shutdown")

    def test_volume(self):
        self.check("unmute volume", "unmute")
        self.check("mute volume", "mute")
        self.check("Set volume to 50%.", "set_volume", level="50")

    def test_volume_phrasings(self):
        for text in ("my volume to zero.", "reduce the volume to 0", "set my laptop volume to zero percent"):
            intent, args = intents.parse(text)
            self.assertEqual((intent, intents.to_level(args["level"])), ("set_volume", 0), text)
        self.assertEqual(intents.to_level(intents.parse("set volume to sixty five")[1]["level"]), 65)
        self.check("mute my device.", "mute")
        self.check("unmute my laptop", "unmute")
        self.check("turn the volume down", "volume_down")
        self.check("increase volume", "volume_up")

    def test_contacts(self):
        self.check("send message to mom", "message", name="mom")
        self.check("send a whatsapp message to raj kumar", "message", name="raj kumar")
        self.check("video call dad on whatsapp", "video_call", name="dad")
        self.check("make a phone call to dad", "phone_call", name="dad")

    def test_questions_go_to_the_model(self):
        for text in (
            "what is an open source license",
            "how do i shut down the system in linux",
            "what is the volume of a sphere",
            "what time is it in tokyo",
            "how do i send a message in python",
        ):
            self.assertEqual(intents.parse(text)[0], "chat", text)

    def test_phone_format(self):
        for raw in ("98765 43210", "098765-43210", "919876543210", "+91 98765 43210"):
            self.assertEqual(intents.format_phone(raw), "+919876543210", raw)
        self.assertEqual(intents.format_phone("+1 (555) 010-0000"), "+15550100000")


class Database(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "test.db")
        db.init_db(self.path)
        con = sqlite3.connect(self.path)
        con.executemany(
            "INSERT INTO contact(name, mobile_no) VALUES (?, ?)",
            [("Grandmom", "1111111111"), ("Mom", "2222222222")],
        )
        con.commit()
        con.close()

    def test_exact_name_wins(self):
        self.assertEqual(db.find_contact_number("mom", self.path), "2222222222")

    def test_empty_or_wildcard_matches_nothing(self):
        for name in ("", "   ", "%", "_"):
            self.assertIsNone(db.find_contact_number(name, self.path), repr(name))


class Commands(unittest.TestCase):
    def setUp(self):
        self.said = []
        for module in (command, features):
            patcher = mock.patch.object(module, "speak", self.said.append)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_shutdown_needs_confirmation(self):
        with mock.patch.object(command, "confirm", return_value=False), \
             mock.patch.object(command.subprocess, "run") as run:
            command.run_command("shut down the system")
        run.assert_not_called()

    def test_shutdown_after_yes(self):
        with mock.patch.object(command, "confirm", return_value=True), \
             mock.patch.object(command.subprocess, "run") as run:
            command.run_command("shut down the system")
        run.assert_called_once_with(["shutdown", "/s", "/t", "5"])

    def test_open_never_runs_paths_or_commands(self):
        with mock.patch.object(db, "find_app", return_value=None), \
             mock.patch.object(db, "find_url", return_value=None), \
             mock.patch("os.startfile") as startfile:
            for text in ("notepad & del x", "c:\\temp\\bad.bat", "device.bat"):
                features.openCommand(text)
            startfile.assert_not_called()
            features.openCommand("notepad")
            startfile.assert_called_once_with("notepad")

    def test_empty_dictation_sends_nothing(self):
        with mock.patch.object(features, "findContact", return_value=("+910000000000", "mom")), \
             mock.patch.object(command, "takecommand", side_effect=["whatsapp", ""]), \
             mock.patch.object(features, "whatsApp") as send:
            command.run_command("send message to mom")
        send.assert_not_called()

    def test_ollama_errors_are_specific(self):
        self.assertIn("not running", features._ollama_error_message(ConnectionError(), "m"))
        missing = ollama.ResponseError("not found", 404)
        self.assertIn("ollama pull m", features._ollama_error_message(missing, "m"))


if __name__ == "__main__":
    unittest.main()
