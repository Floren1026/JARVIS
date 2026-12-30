"""Run the isolated desktop smoke suite without a model account or real microphone."""
import os
from pathlib import Path
import subprocess
import sys

SUITES = "components shell_ui window_size connection_ui backup reminder_page pet center reliability architecture answers_ui auto_voice focus goal_ui identity inbox learning_ui live_speech plan_ui proactive_ui resume_ui skills_ui memory goal reminders auto_execute topic_context working_context".split()


def main():
    root = Path(__file__).resolve().parents[1]
    failures = []
    for suite in SUITES:
        try:
            result = subprocess.run(
                [sys.executable, "-X", "utf8", "-m", "tests.test_" + suite],
                cwd=root,
                env=dict(os.environ, QT_QPA_PLATFORM="offscreen"),
                timeout=150,
                capture_output=True,
                encoding="utf8",
                errors="replace",
            )
        except subprocess.TimeoutExpired:
            failures.append(suite)
            print("TIMEOUT", suite, flush=True)
            continue
        if result.returncode:
            failures.append(suite)
            print("FAIL", suite, result.stdout[-800:], result.stderr[-1200:], flush=True)
        else:
            print("PASS", suite, flush=True)
    if failures:
        raise SystemExit("Failed suites " + ", ".join(failures))


if __name__ == "__main__":
    main()
