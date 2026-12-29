"""Deliberately failing test: proves the merge gate refuses a red pull request. Never merge."""
import unittest


class GateMustRefuse(unittest.TestCase):
    def test_deliberate_failure(self):
        self.fail("deliberate failure: the gate must refuse this pull request")
