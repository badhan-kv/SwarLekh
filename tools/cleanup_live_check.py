"""Run the real cleanup model on fixed sentences and, optionally, on saved
dictations, to judge a change of model, prompt or word check. Text only: no
microphone, no clipboard, nothing written to history.

Usage (from anywhere):
    python tools/cleanup_live_check.py                  # fixed sentences
    python tools/cleanup_live_check.py --history 8      # plus the 8 newest saved dictations
    python tools/cleanup_live_check.py --effort medium --model openai/gpt-oss-120b
    python tools/cleanup_live_check.py --prompt-suffix "Extra rule to try."

Needs the Groq key already stored by the app. Saved dictations are sent to Groq
and printed, so do not paste the output into anything shared.

Limits (Groq response headers, read 2026-12-12): 1000 requests/day and 8000
tokens/minute; the docs list 200000 tokens/day. Calls run one at a time with a
pause between cases (default 14 s), so a full run takes a few minutes.
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import command_router  # noqa: E402
import config  # noqa: E402
import groq_cleanup  # noqa: E402
import verify  # noqa: E402
from normalize import normalize  # noqa: E402

CASES = [
    ("transcribe", "The battery is no not battery the cell is the power."),
    ("transcribe", "The battery is, no, not battery, the cell is the power."),
    ("transcribe", "The meeting is in room four, no, not room four, the big hall is booked."),
    ("transcribe", "I want the red one scratch that the green one."),
    ("transcribe", "Charge it fully before the trip. We leave on Tuesday, sorry, I mean Thursday, so pack tonight."),
    ("transcribe", "There is no power in the cell and it is not the battery."),
    ("transcribe", "So, I think we should not ship it on Monday so that the team has time to test. "
                   "Can you tell me what is still missing? The meeting is at 3.30 pm and it costs 25 dollars."),
    ("notes", "I need to call Priya about the quotation. Also the sensor data sheet is still missing. "
              "Oh and the quotation has to include shipping."),
    ("notes", "so the laser needs a new mount. we should book the lab for Tuesday. the mount has to fit "
              "the old table. I still have to send the report to Anil. and for Tuesday ask who else needs the lab."),
]


def _history_cases(count: int) -> list[tuple[str, str]]:
    folder = config.get_history_dir()
    if not folder:
        sys.exit("No custom history folder is set; nothing to replay.")
    paths = sorted(Path(folder).glob("*.json"))[-count:]
    records = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
    return [command_router.route(r["raw_transcript"]) for r in records if r["raw_transcript"].strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--history", type=int, default=0, help="also replay the N newest saved dictations")
    parser.add_argument("--model", default=groq_cleanup.DEFAULT_MODEL)
    parser.add_argument("--effort", default="low", choices=["low", "medium", "high"])
    parser.add_argument("--prompt-suffix", default="", help="extra rule appended to both prompts")
    parser.add_argument("--pause", type=float, default=14.0, help="seconds between cases")
    args = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    import truststore

    truststore.inject_into_ssl()
    credentials = config.load_config()
    if credentials is None:
        sys.exit("No Groq key stored. Start the app once and enter it.")

    if args.prompt_suffix:
        for mode in groq_cleanup.PROMPTS:
            groq_cleanup.PROMPTS[mode] += "\n\n" + args.prompt_suffix

    real_post = groq_cleanup.requests.post

    def post(url, **kwargs):
        kwargs["json"]["reasoning_effort"] = args.effort
        if args.effort != "low":
            kwargs["json"]["max_completion_tokens"] = 4000  # reasoning eats the budget otherwise
        response = real_post(url, **kwargs)
        used = response.json().get("usage", {}).get("total_tokens") if response.ok else response.text[:200]
        print(f"  [HTTP {response.status_code}, tokens/error: {used}, "
              f"requests left today: {response.headers.get('x-ratelimit-remaining-requests')}]")
        return response

    groq_cleanup.requests.post = post

    cases = CASES + (_history_cases(args.history) if args.history else [])
    for number, (mode, text) in enumerate(cases):
        if number:
            time.sleep(args.pause)
        print(f"\n--- {mode}: {text}")
        started = time.monotonic()
        try:
            output = groq_cleanup.clean(credentials["GROQ_API_KEY"], mode, text, model=args.model)
        except Exception as exc:
            print(f"FAILED: {exc}")
            continue
        print(f"OUT ({time.monotonic() - started:.1f}s):\n{output}")
        droppable = groq_cleanup.NOTES_DROPPABLE if mode == "notes" else frozenset()
        missing = verify.missing_words(normalize(text), output, droppable)
        if missing:
            print(f"words missing: {sorted(missing)}")


if __name__ == "__main__":
    main()
