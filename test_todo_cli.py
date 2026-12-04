import contextlib
import io
import os
import tempfile
import unittest

from todo import (
    add,
    by_priority,
    clear_done,
    complete,
    format_todos,
    load,
    main,
    overdue,
    pending,
    remove,
    save,
    search,
    update,
)


class TodoTests(unittest.TestCase):
    def test_add_creates_open_todo(self):
        todos = add([], "write tests")
        self.assertEqual(todos[0]["text"], "write tests")
        self.assertFalse(todos[0]["done"])

    def test_add_rejects_blank_text(self):
        with self.assertRaises(ValueError):
            add([], "   ")

    def test_complete_marks_done(self):
        todos = add([], "ship it")
        complete(todos, 0)
        self.assertTrue(todos[0]["done"])

    def test_remove_drops_item(self):
        todos = add(add([], "one"), "two")
        self.assertEqual([todo["text"] for todo in remove(todos, 0)], ["two"])

    def test_pending_filters_done_items(self):
        todos = add(add([], "one"), "two")
        complete(todos, 0)
        self.assertEqual([todo["text"] for todo in pending(todos)], ["two"])

    def test_format_empty_list(self):
        self.assertEqual(format_todos([]), "No todos yet.")

    def test_save_and_load_roundtrip(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "todos.json")
            save(path, add([], "persist"))
            self.assertEqual(load(path)[0]["text"], "persist")


class ClearDoneTests(unittest.TestCase):
    def test_removes_done_items(self):
        todos = add(add([], "one"), "two")
        complete(todos, 0)
        self.assertEqual([todo["text"] for todo in clear_done(todos)], ["two"])

    def test_keeps_pending_items(self):
        todos = add(add([], "one"), "two")
        self.assertEqual(
            [todo["text"] for todo in clear_done(todos)],
            ["one", "two"],
        )

    def test_does_not_mutate_input(self):
        todos = add(add([], "one"), "two")
        complete(todos, 0)
        clear_done(todos)
        self.assertEqual(len(todos), 2)
        self.assertTrue(todos[0]["done"])

    def test_empty_list(self):
        self.assertEqual(clear_done([]), [])


class DueDateTests(unittest.TestCase):
    def test_add_stores_due_date(self):
        todos = add([], "pay rent", due="2026-11-15")
        self.assertEqual(todos[0]["due"], "2026-11-15")

    def test_add_without_due_date_stores_none(self):
        todos = add([], "someday")
        self.assertIsNone(todos[0]["due"])

    def test_add_rejects_bad_due_date(self):
        with self.assertRaises(ValueError):
            add([], "pay rent", due="15/11/2026")

    def test_overdue_lists_only_unfinished_past_items(self):
        todos = add([], "past", due="2026-11-10")
        add(todos, "future", due="2026-11-20")
        add(todos, "undated")
        add(todos, "done", due="2026-11-01")
        complete(todos, 3)
        self.assertEqual(
            [todo["text"] for todo in overdue(todos, today="2026-11-16")],
            ["past"],
        )

    def test_overdue_excludes_due_today(self):
        todos = add([], "today", due="2026-11-16")
        self.assertEqual(overdue(todos, today="2026-11-16"), [])


class PriorityTests(unittest.TestCase):
    def test_add_defaults_to_medium(self):
        todos = add([], "write tests")
        self.assertEqual(todos[0]["priority"], "medium")

    def test_add_stores_priority(self):
        todos = add([], "pay rent", priority="high")
        self.assertEqual(todos[0]["priority"], "high")

    def test_add_rejects_unknown_priority(self):
        with self.assertRaises(ValueError):
            add([], "pay rent", priority="urgent")

    def test_by_priority_returns_only_matching_in_order(self):
        todos = add([], "low one", priority="low")
        add(todos, "high one", priority="high")
        add(todos, "low two", priority="low")
        self.assertEqual(
            [todo["text"] for todo in by_priority(todos, "low")],
            ["low one", "low two"],
        )

    def test_by_priority_rejects_unknown_priority(self):
        with self.assertRaises(ValueError):
            by_priority([], "urgent")

    def test_format_includes_priority(self):
        todos = add([], "pay rent", due="2026-11-15", priority="high")
        self.assertEqual(
            format_todos(todos),
            "1. [ ] pay rent [high] (due 2026-11-15)",
        )


class UpdateTests(unittest.TestCase):
    def test_partial_update_preserves_other_fields(self):
        todos = add([], "old text", due="2026-11-15", priority="high")
        update(todos, 0, text="  new text  ")
        self.assertEqual(todos[0]["text"], "new text")
        self.assertEqual(todos[0]["due"], "2026-11-15")
        self.assertEqual(todos[0]["priority"], "high")

    def test_update_due_and_priority(self):
        todos = add([], "pay rent")
        update(todos, 0, due="2026-12-01", priority="low")
        self.assertEqual(todos[0]["due"], "2026-12-01")
        self.assertEqual(todos[0]["priority"], "low")

    def test_clearing_due(self):
        todos = add([], "pay rent", due="2026-11-15")
        update(todos, 0, due="")
        self.assertIsNone(todos[0]["due"])

    def test_rejects_blank_text(self):
        todos = add([], "pay rent")
        with self.assertRaises(ValueError):
            update(todos, 0, text="   ")

    def test_rejects_unknown_priority(self):
        todos = add([], "pay rent")
        with self.assertRaises(ValueError):
            update(todos, 0, priority="urgent")

    def test_cli_edit_updates_saved_todos(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "todos.json")
            save(path, add([], "old", due="2026-11-15", priority="high"))
            with contextlib.redirect_stdout(io.StringIO()):
                main(
                    [
                        "--file",
                        path,
                        "edit",
                        "1",
                        "--text",
                        "new",
                        "--priority",
                        "low",
                    ]
                )
            todo = load(path)[0]
        self.assertEqual(todo["text"], "new")
        self.assertEqual(todo["priority"], "low")
        self.assertEqual(todo["due"], "2026-11-15")


class SearchTests(unittest.TestCase):
    def test_search_matches_case_insensitively_in_order(self):
        todos = add(add(add([], "Write report"), "read book"), "WRITE tests")
        self.assertEqual(
            [todo["text"] for todo in search(todos, "write")],
            ["Write report", "WRITE tests"],
        )

    def test_search_returns_empty_when_nothing_matches(self):
        todos = add([], "write report")
        self.assertEqual(search(todos, "garden"), [])

    def test_search_blank_query_returns_empty(self):
        todos = add([], "write report")
        self.assertEqual(search(todos, "   "), [])


class ExportTests(unittest.TestCase):
    def test_export_csv_writes_header_and_rows(self):
        import csv

        from todo import export_csv

        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "todos.csv")
            export_csv(
                [{"done": False, "text": "a,b", "created": "2026-01-01"}],
                path,
            )
            with open(path, encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
        self.assertEqual(rows[0], ["done", "text", "created"])
        self.assertEqual(rows[1][1], "a,b")


class StatsTests(unittest.TestCase):
    def test_counts_statuses(self):
        from todo import add, complete, stats

        todos = add([], "one", due="2026-11-10")
        add(todos, "two")
        complete(todos, 1)
        self.assertEqual(
            stats(todos, today="2026-11-16"),
            {"total": 2, "done": 1, "pending": 1, "overdue": 1},
        )

    def test_empty(self):
        from todo import stats

        self.assertEqual(
            stats([]), {"total": 0, "done": 0, "pending": 0, "overdue": 0}
        )


if __name__ == "__main__":
    unittest.main()
