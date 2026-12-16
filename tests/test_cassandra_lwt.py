"""Driver-result regression checks, independent of a running Cassandra server."""
import datetime as dt
import unittest
import uuid
from collections import namedtuple
from unittest.mock import Mock
from app.storage import CassandraStore, conditional_batch_applied


Row = namedtuple("Row", "applied property_id stay_date reservation_id")


class Result:
    def __init__(self, rows):
        self.rows = rows

    def __iter__(self):
        return iter(self.rows)

    @property
    def was_applied(self):
        if len(self.rows) != 1:
            raise RuntimeError("LWT result should have exactly one row")
        return self.rows[0][0]


class CassandraLWTTests(unittest.TestCase):
    def test_batch_accepted(self):
        self.assertIs(conditional_batch_applied(Result([(True,)])), True)

    def test_batch_rejected_with_multiple_conflicting_rows(self):
        rid = uuid.uuid4()
        rows = [Row(False, "p01", dt.date(2027, 1, day), rid) for day in (1, 2)]
        self.assertIs(conditional_batch_applied(Result(rows)), False)

    def test_claim_uses_batch_result_and_preserves_cql(self):
        store = CassandraStore.__new__(CassandraStore)
        store.q = Mock(return_value=Result([(False,), (False,)]))
        rid = str(uuid.uuid4())
        self.assertIs(store.claim("p01", ["2027-01-01", "2027-01-02"], rid), False)
        query, parameters, serial = store.q.call_args.args
        self.assertEqual(query.count("IF NOT EXISTS"), 2)
        self.assertTrue(query.startswith("BEGIN BATCH ") and query.endswith(" APPLY BATCH"))
        self.assertEqual(parameters, ("p01", dt.date(2027, 1, 1), uuid.UUID(rid), "p01", dt.date(2027, 1, 2), uuid.UUID(rid)))
        self.assertIs(serial, True)

    def test_unexpected_results_are_not_silently_accepted(self):
        for rows in ([], [(None,)], [(True,), (False,)]):
            with self.subTest(rows=rows), self.assertRaises(RuntimeError):
                conditional_batch_applied(Result(rows))
