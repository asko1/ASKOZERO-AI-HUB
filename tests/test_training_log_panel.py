from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class TrainingLogPanelTests(unittest.TestCase):
    def test_training_log_is_expandable_live_and_multiline_readable(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
        self.assertIn("trainingLogExpanded", app)
        self.assertIn('aria-live="polite"', app)
        self.assertIn('role="log"', app)
        self.assertIn("trainingLogFollowRef.current", app)
        self.assertIn("appendBoundedLogEntry", app)
        self.assertIn("training-live-log.expanded", css)
        self.assertIn("white-space: pre-wrap", css)

    def test_training_log_stays_in_right_sidebar_and_expands_to_two_thirds_width(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        css = (ROOT / "src" / "styles.css").read_text(encoding="utf-8")
        training_side_start = app.index('<aside className="training-side">')
        log_start = app.index('training-log-panel')
        aside_end = app.index('</aside>', training_side_start)
        self.assertGreaterEqual(log_start, training_side_start)
        self.assertLess(log_start, aside_end)
        self.assertIn('width: 66vw;', css)
        self.assertIn('position: fixed;', css)
        self.assertNotIn('grid-column: 1 / -1;', css[css.index('Build 80 R6: training log'):css.index('Build 80 R6: training log') + 700])

    def test_redundant_training_log_clear_and_duplicate_journal_shortcut_are_removed(self):
        app = (ROOT / "src" / "App.tsx").read_text(encoding="utf-8")
        self.assertNotIn("ui.trainingClearLog", app)
        self.assertNotIn("ui.trainingClearLogTooltip", app)
        self.assertNotIn("ui.trainingOpenFullJournal", app)
        # The single process-journal entry point remains in the training actions.
        self.assertIn("ui.trainingProcessJournal", app)
        self.assertNotIn("setTrainingLogs((old) => [...old.slice(-299), formatAppMessage(ui.imageThumbnailLoadFailed", app)


if __name__ == "__main__":
    unittest.main()
