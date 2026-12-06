import contextlib
import io
import os
import pathlib
import sys
import tempfile
import unittest
from unittest import mock


SOURCE_DIR = pathlib.Path(__file__).resolve().parents[1] / "source"
sys.path.insert(0, str(SOURCE_DIR))

import main


class LibraryManagerCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.original_directory = os.getcwd()
        self.original_logger = main.logger.log
        self.messages = []
        main.logger.log = self.messages.append

    def tearDown(self):
        os.chdir(self.original_directory)
        main.logger.log = self.original_logger
        main.functions.clear()
        main.libraries.clear()
        main.variables.clear()
        main.call_stack.clear()
        main.script_file_stack.clear()

    def test_compiled_library_function_can_run_helper_file(self):
        with tempfile.TemporaryDirectory(prefix="scriptb-library-test-") as temp_dir:
            root = pathlib.Path(temp_dir)
            library_folder = root / "sample"
            library_folder.mkdir()
            (library_folder / "functions.sb").write_text(
                "func invoke\n"
                "setvar result !calc 6 * 7!\n"
                "runfile helper.sb\n"
                "end\n",
                encoding="utf-8",
            )
            (root / "helper.sb").write_text(
                "print helper-ran\n",
                encoding="utf-8",
            )
            caller = root / "caller.sb"
            caller.write_text(
                "import sample\n"
                "call sample.invoke\n",
                encoding="utf-8",
            )

            try:
                os.chdir(root)
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertTrue(main.compile_library(str(library_folder)))
                    self.assertTrue(main.run_custom_file(str(caller)))
            finally:
                os.chdir(self.original_directory)

        self.assertIn("helper-ran", self.messages)
        self.assertEqual(main.script_file_stack, [])

    def test_gui_event_uses_main_module_when_running_as_script(self):
        main_script = sys.modules["__main__"]
        with mock.patch.dict(sys.modules, {"main": None}):
            with mock.patch.object(
                main_script,
                "runcommand",
                create=True,
            ) as command_runner:
                main.gui._run_script("print event")
        command_runner.assert_called_once_with("print event")


if __name__ == "__main__":
    unittest.main()
