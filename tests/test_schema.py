"""Regression tests for the actual bundled Cassandra DDL loader."""
import re
import unittest
from app.storage import ROOT, schema_statements


class CassandraSchemaTests(unittest.TestCase):
    def test_bundled_schema_has_twelve_create_statements(self):
        statements = schema_statements((ROOT / "db/schema.cql").read_text(encoding="utf-8-sig"))
        names = [re.fullmatch(r"CREATE TABLE IF NOT EXISTS (\w+)\s*\(.+", s, re.S) for s in statements]
        self.assertTrue(all(names), statements)
        self.assertEqual(len(names), 12)
        self.assertEqual(len({m.group(1) for m in names}), 12)
        self.assertEqual(names[-1].group(1), "reservation_work")

    def test_comment_with_semicolon_and_windows_bom(self):
        source = "\ufeff-- Eight bounded work buckets; rows are removed.\r\n" \
                 "CREATE TABLE IF NOT EXISTS work (id int PRIMARY KEY);\r\n" \
                 "  // another comment; ignored\r\n"
        self.assertEqual(schema_statements(source), ["CREATE TABLE IF NOT EXISTS work (id int PRIMARY KEY)"])
