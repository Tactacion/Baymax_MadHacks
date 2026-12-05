"""Offline tests. No camera, external API or robot process is started."""
import contextlib
import io
import unittest
from unittest.mock import patch

import run_all_tests as runner


class ReportingTests(unittest.TestCase):
    def setUp(self):
        self.r = runner.TestRunner()
        self.output = io.StringIO()
        self.addCleanup(patch.stopall)
        patch.object(runner.subprocess, 'run', side_effect=AssertionError('live test launched')).start()
        patch.object(runner.time, 'sleep').start()
        redirect = contextlib.redirect_stdout(self.output)
        redirect.__enter__()
        self.addCleanup(redirect.__exit__, None, None, None)

    def all_pass(self):
        self.r.results = [dict(name=t['name'], status='passed', time=0, required=t['required'])
                          for t in self.r.tests]

    def test_all_required_pass(self):
        self.all_pass()
        self.assertTrue(self.r.print_results())
        self.assertIn('not a safety certification', self.output.getvalue())
        self.assertNotIn('SYSTEM READY', self.output.getvalue())

    def test_optional_failure_not_required_failure(self):
        self.all_pass()
        self.r.results[3]['status'] = 'failed'
        self.assertTrue(self.r.print_results())
        self.assertIn('Optional tests did not pass', self.output.getvalue())

    def test_missing_required_result(self):
        self.all_pass()
        self.r.results.pop(0)
        self.assertFalse(self.r.print_results())

    def test_no_results(self):
        self.assertFalse(self.r.print_results())

    def test_required_skipped_even_if_result_flag_missing(self):
        self.all_pass()
        self.r.results[0] = dict(name=self.r.tests[0]['name'], status='skipped', time=0)
        self.assertFalse(self.r.print_results())
        self.assertIn('Webcam Feed', self.output.getvalue())

    def test_failed_timeout_error(self):
        for status in ('failed', 'timeout', 'error'):
            with self.subTest(status=status):
                self.all_pass()
                self.r.results[1]['status'] = status
                self.assertFalse(self.r.print_results())

    def test_duplicate_result(self):
        self.all_pass()
        self.r.results.append(self.r.results[0].copy())
        self.assertFalse(self.r.print_results())

    def test_skip_keeps_required_flag(self):
        with patch('builtins.input', return_value='s'):
            result = self.r.run_test(self.r.tests[0])
        self.assertEqual(result['status'], 'skipped')
        self.assertTrue(result['required'])
        runner.subprocess.run.assert_not_called()

    def test_default_lists_without_launching(self):
        self.assertEqual(runner.main([]), 0)
        self.assertIn('No tests were executed', self.output.getvalue())
        runner.subprocess.run.assert_not_called()

    def test_cancel_returns_nonzero(self):
        with patch('builtins.input', return_value='n'):
            self.assertEqual(runner.main(['--run-live']), 2)
        runner.subprocess.run.assert_not_called()

    def test_main_returns_failure_from_runner(self):
        with patch.object(runner.TestRunner, 'run_all', return_value=1):
            self.assertEqual(runner.main(['--run-live']), 1)

    def test_run_all_propagates_failure_and_resets(self):
        self.all_pass()  # prior run must not leak into this run
        def fake_run(test):
            return dict(name=test['name'], time=0, required=test['required'],
                        status='failed' if test['name'] == 'Webcam Feed' else 'passed')
        with patch('builtins.input', return_value='y'), \
             patch.object(runner.Path, 'exists', return_value=True), \
             patch.object(self.r, 'run_test', side_effect=fake_run):
            self.assertEqual(self.r.run_all(), 1)
        self.assertEqual(len(self.r.results), len(self.r.tests))
        runner.subprocess.run.assert_not_called()

    def test_missing_directory_not_success(self):
        with patch('builtins.input', return_value='y'), \
             patch.object(runner.Path, 'exists', return_value=False):
            self.assertEqual(self.r.run_all(), 1)
        runner.subprocess.run.assert_not_called()

    def test_unexpected_result_not_success(self):
        self.all_pass()
        self.r.results.append(dict(name='unplanned', status='passed', time=0))
        self.assertFalse(self.r.print_results())

    def test_timeout_count_reported(self):
        self.all_pass()
        self.r.results[0]['status'] = 'timeout'
        self.assertFalse(self.r.print_results())
        self.assertIn('Timeouts: 1', self.output.getvalue())


if __name__ == '__main__':
    unittest.main()
