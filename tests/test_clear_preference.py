from tempfile import TemporaryDirectory
from unittest import TestCase
from python_core.policy import Policy


class ClearPreferenceTests(TestCase):
    """Check that the clear-confirmation toggle is stored in SQLite."""
    def test_persistence(self):
        """Save and reload both values and reject invalid preference input."""
        with TemporaryDirectory() as folder:
            policy = Policy(folder)
            self.assertFalse(policy.state()["skip_clear"])
            policy.set_skip_clear(True)
            self.assertTrue(Policy(folder).state()["skip_clear"])
            with self.assertRaises(ValueError):
                policy.set_skip_clear("false")
            policy.set_skip_clear(False)
            self.assertFalse(Policy(folder).state()["skip_clear"])
