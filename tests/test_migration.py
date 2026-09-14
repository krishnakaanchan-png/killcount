import unittest


class MigrationTests(unittest.TestCase):
    def test_historical_client_cannot_make_third_party_calls(self):
        from killcount.client import make_client
        with self.assertRaisesRegex(RuntimeError, "Microsoft Azure OpenAI"):
            make_client()

    def test_historical_generator_imports_without_anthropic(self):
        from killcount.generate import _create
        with self.assertRaisesRegex(RuntimeError, "Microsoft Azure OpenAI"):
            _create(None, None)