from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, rule

from lab.fixture import cistern
from pitts.engine import Status


class Ledger(RuleBasedStateMachine):
    def __init__(self):
        super().__init__()
        self.row = cistern(b'{"unit":"L","volume":2400}').ledger[-1]
        self.original = self.row

    @rule(key=st.text(min_size=1, max_size=20))
    def revise(self, key):
        before = self.row
        self.row = self.row.invalidate(key)
        if key != before.candidate:
            assert self.row.status == Status.unknown and not self.row.evidence

    @rule()
    def review(self):
        self.row = self.row.review(self.row.candidate, "claimed")

    @rule()
    def recheck(self):
        self.row = cistern(b'{"unit":"L","volume":2400}').ledger[-1]

    @invariant()
    def linked(self):
        if self.row.status == Status.verified:
            assert self.row == self.original


TestLedger = Ledger.TestCase
