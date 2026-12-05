#!/usr/bin/env python3
"""
Master Test Runner
Runs all component tests and provides comprehensive report
"""

import argparse
import subprocess
import sys
import time
from pathlib import Path

class TestRunner:
    def __init__(self):
        self.tests = [
            {
                'name': 'Webcam Feed',
                'file': 'tests/test_1_webcam.py',
                'description': 'Tests webcam capture and display',
                'interactive': True,
                'required': True
            },
            {
                'name': 'Gemini Vision',
                'file': 'tests/test_2_gemini_vision.py',
                'description': 'Tests Gemini 2.5 Pro image analysis',
                'interactive': False,
                'required': True
            },
            {
                'name': 'Viam Robot',
                'file': 'tests/test_3_viam_robot.py',
                'description': 'Tests robot connection and movements',
                'interactive': False,
                'required': True
            },
            {
                'name': 'Fish Audio TTS',
                'file': 'tests/test_4_fish_audio.py',
                'description': 'Tests text-to-speech generation',
                'interactive': False,
                'required': False  # Optional
            },
            {
                'name': 'Full Integration',
                'file': 'tests/test_5_integration.py',
                'description': 'Tests complete workflow',
                'interactive': False,
                'required': True
            }
        ]
        self.results = []

    def print_header(self):
        print("\n" + "="*70)
        print("🧪 TELE-KINETIC AGENT - COMPREHENSIVE TEST SUITE")
        print("="*70)
        print("\nThis will test all components of your robot agent:")
        print("  1. Webcam feed (OpenCV)")
        print("  2. AI vision (Gemini 2.5 Pro)")
        print("  3. Robot control (Viam)")
        print("  4. Voice synthesis (Fish Audio) [Optional]")
        print("  5. Full integration")
        print("\n" + "="*70)

    def run_test(self, test):
        """Run a single test and return result"""
        print(f"\n{'='*70}")
        print(f"Running: {test['name']}")
        print(f"Description: {test['description']}")

        if test['interactive']:
            print("\n⚠️  INTERACTIVE TEST")
            print("This test will open a window. Follow on-screen instructions.")
            response = input("Press ENTER to continue, or 's' to skip: ")
            if response.lower() == 's':
                return {'name': test['name'], 'status': 'skipped', 'time': 0, 'required': test['required']}

        print(f"{'='*70}\n")

        start_time = time.time()

        try:
            result = subprocess.run(
                [sys.executable, test['file']],
                capture_output=False,
                text=True,
                timeout=120  # 2 minute timeout
            )

            elapsed = time.time() - start_time

            if result.returncode == 0:
                return {
                    'name': test['name'],
                    'status': 'passed',
                    'time': elapsed,
                    'required': test['required']
                }
            else:
                return {
                    'name': test['name'],
                    'status': 'failed',
                    'time': elapsed,
                    'required': test['required']
                }

        except subprocess.TimeoutExpired:
            return {
                'name': test['name'],
                'status': 'timeout',
                'time': 120,
                'required': test['required']
            }

        except Exception as e:
            return {
                'name': test['name'],
                'status': 'error',
                'error': str(e),
                'time': 0,
                'required': test['required']
            }

    def print_results(self):
        """Print comprehensive test results"""
        print("\n" + "="*70)
        print("📊 TEST RESULTS SUMMARY")
        print("="*70)

        passed = sum(1 for r in self.results if r['status'] == 'passed')
        failed = sum(1 for r in self.results if r['status'] == 'failed')
        skipped = sum(1 for r in self.results if r['status'] == 'skipped')
        errors = sum(1 for r in self.results if r['status'] == 'error')
        timeouts = sum(1 for r in self.results if r['status'] == 'timeout')
        expected = {t['name']: t for t in self.tests}

        for result in self.results:
            status_icon = {
                'passed': '✅',
                'failed': '❌',
                'skipped': '⏭️ ',
                'timeout': '⏱️ ',
                'error': '💥'
            }

            icon = status_icon.get(result['status'], '❓')
            required = " [REQUIRED]" if expected.get(result['name'], {}).get('required') else " [OPTIONAL]"
            time_str = f"({result['time']:.2f}s)" if result['time'] > 0 else ""

            print(f"{icon} {result['name']:<25} {result['status'].upper():<10} {time_str}{required}")

        print("\n" + "-"*70)
        print(f"Total Tests: {len(self.results)}")
        print(f"  ✅ Passed:  {passed}")
        print(f"  ❌ Failed:  {failed}")
        print(f"  ⏭️  Skipped: {skipped}")
        print(f"  💥 Errors:  {errors}")

        print(f"  Timeouts: {timeouts}")

        # Treat the declared test list as authoritative, not result flags.
        by_name = {}
        duplicate = set()
        for result in self.results:
            name = result['name']
            if name in by_name:
                duplicate.add(name)
            by_name[name] = result
        required_incomplete = [name for name, test in expected.items()
                               if test['required'] and
                               by_name.get(name, {}).get('status') != 'passed']
        unexpected = set(by_name) - set(expected)
        optional_incomplete = [name for name, test in expected.items()
                               if not test['required'] and
                               by_name.get(name, {}).get('status') != 'passed']
        print("\n" + "="*70)
        if duplicate or unexpected:
            print("Invalid result set (duplicate or unexpected test names)")
        if required_incomplete:
            print("Required tests not passed:")
            for name in required_incomplete:
                print(f"  - {name}: {by_name.get(name, {}).get('status', 'missing')}")
        if optional_incomplete:
            print("Optional tests did not pass: " + ", ".join(optional_incomplete))
        passed_required = not (required_incomplete or duplicate or unexpected)
        print("Required component checks passed." if passed_required
              else "Required component checks incomplete or failed.")
        print("Component test results are not a safety certification or authorization to operate hardware.")
        return passed_required

    def run_all(self):
        """Run all tests"""
        self.results = []
        self.print_header()

        print("\n" + "="*70)
        response = input("Ready to start testing? (y/n): ")

        if response.lower() != 'y':
            print("Tests cancelled.")
            return 2

        # Check if tests directory exists
        tests_dir = Path('tests')
        if not tests_dir.exists():
            print(f"\n❌ Tests directory not found!")
            print(f"   Expected: {tests_dir.absolute()}")
            return 1

        # Run each test
        for test in self.tests:
            test_file = Path(test['file'])
            if not test_file.exists():
                print(f"\n⚠️  Test file not found: {test['file']}")
                self.results.append({
                    'name': test['name'],
                    'status': 'error',
                    'error': 'File not found',
                    'time': 0,
                    'required': test['required']
                })
                continue

            result = self.run_test(test)
            self.results.append(result)

            # Brief pause between tests
            time.sleep(1)

        # Exit status is suitable for automation, but not a safety signal.
        return 0 if self.print_results() else 1


def main(argv=None):
    parser = argparse.ArgumentParser(description="Report component-test outcomes")
    parser.add_argument('--run-live', action='store_true',
                        help='Opt in to existing hardware/API tests; requires confirmation')
    args = parser.parse_args(argv)
    runner = TestRunner()
    if not args.run_live:
        for test in runner.tests:
            required = 'required' if test['required'] else 'optional'
            print(f"{test['name']} ({required}): {test['description']}")
        print("No tests were executed. This is a test inventory only.")
        return 0
    return runner.run_all()


if __name__ == '__main__':
    sys.exit(main())
