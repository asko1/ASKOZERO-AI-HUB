import unittest

from python.training_runtime import declared_cli_flags, cli_flag_takes_value, cli_flag_choices


class TrainingCliFlagTests(unittest.TestCase):
    def test_literal_method_choices_are_detected(self):
        source = '''\nimport argparse\nparser = argparse.ArgumentParser()\nparser.add_argument("--method", choices=("LoRA", "DoRA", "Full Fine-Tuning"))\n'''
        self.assertEqual(cli_flag_choices(source, "--method"), ["LoRA", "DoRA", "Full Fine-Tuning"])
        self.assertEqual(cli_flag_choices(source, "--missing"), [])

    def test_reads_real_argparse_flags(self):
        source = '''\nimport argparse\nparser = argparse.ArgumentParser()\nparser.add_argument("--qlora", action="store_true")\nparser.add_argument("--resume-from-checkpoint", type=str)\n'''
        self.assertEqual(declared_cli_flags(source), {"--qlora", "--resume-from-checkpoint"})

    def test_ignores_comments_and_help_text(self):
        source = '''\nimport argparse\n# parser.add_argument("--qlora", action="store_true")\nparser = argparse.ArgumentParser()\nparser.add_argument("--method", help="Use --qlora when supported")\n'''
        self.assertNotIn("--qlora", declared_cli_flags(source))
        self.assertIn("--method", declared_cli_flags(source))

    def test_resume_boolean_flag_does_not_accept_checkpoint_path(self):
        source = '''\nimport argparse\nparser = argparse.ArgumentParser()\nparser.add_argument("--resume", action="store_true")\nparser.add_argument("--resume-from-checkpoint", type=str)\n'''
        self.assertFalse(cli_flag_takes_value(source, "--resume"))
        self.assertTrue(cli_flag_takes_value(source, "--resume-from-checkpoint"))
        self.assertIsNone(cli_flag_takes_value(source, "--missing"))

    def test_bad_source_is_safe(self):
        self.assertEqual(declared_cli_flags("def broken(:"), set())
        self.assertIsNone(cli_flag_takes_value("def broken(:", "--resume"))


if __name__ == "__main__":
    unittest.main()
