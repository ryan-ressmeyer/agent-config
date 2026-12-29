# /// script
# requires-python = ">=3.11"
# ///
"""Behavior tests for spoken-note extraction and compiler routing."""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOLS = Path(__file__).resolve().parents[1] / "assets" / "tools"
sys.path.insert(0, str(TOOLS))

from parser import parse_script, parse_slides, route
from performance import parse_performance

SLIDES = """---
marp: true
---
# One
---
# Two
---
# Three
---
# Four
"""


class TestPerformance(unittest.TestCase):
    def test_shared_script_passages_are_ordered_by_first_slide(self):

        performance = parse_performance(
            SLIDES,
            """## @three
This is third.
## @two, @one
Both slides share this.
""",
        )
        self.assertEqual(performance.slide_ids, ("one", "two", "three", "four"))
        first, third, fourth = performance.passages
        self.assertEqual(first.slide_ids, ("one", "two"))
        self.assertEqual(first.word_count, 4)
        self.assertEqual((first.source.path, first.source.line), ("script.md", 3))
        self.assertEqual(third.slide_ids, ("three",))
        self.assertEqual(fourth.slide_ids, ("four",))
        self.assertEqual(performance.warnings, ())
        self.assertEqual(fourth.status, "missing")
        self.assertEqual((fourth.source.path, fourth.source.line), ("slides.md", 10))
        self.assertTrue(fourth.gaps)

    def test_invalid_script_selectors_fail_with_location(self):

        for header, message in [
            ("@absent", "unknown slide id"),
            ("@two..one", "runs backwards"),
            ("@one, @one..two", "covered by multiple blocks"),
            ("@one, three", "bad selector"),
            ("@", "bad selector"),
        ]:
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, message):
                parse_performance(SLIDES, f"\n## {header}\nA draft.\n")

    def test_explicit_cues_preserve_speech_and_validate_source_lines(self):

        performance = parse_performance(
            SLIDES,
            """## @one
<!-- @ a multiline
author comment -->
**Our line** (in blue) takes two seconds (play). @(->) Next.
@(advance) _Another build._ @(→) And @(play) then @(pause 2.5s).
@(wait for video) @(missing) Hidden? @(pause eight seconds)
Now @(play
""",
            script_source="draft.md",
        )
        passage = performance.passages[0]
        self.assertEqual(passage.status, "incomplete")
        self.assertEqual(
            [(event.kind, event.seconds) for event in passage.events],
            [
                ("speech", None),
                ("advance", None),
                ("speech", None),
                ("advance", None),
                ("speech", None),
                ("advance", None),
                ("speech", None),
                ("play", None),
                ("speech", None),
                ("pause", 2.5),
                ("wait-for-video", None),
                ("speech", None),
                ("speech", None),
            ],
        )
        self.assertEqual(
            [event.text for event in passage.events if event.kind == "speech"],
            [
                "Our line (in blue) takes two seconds (play).",
                "Next.",
                "Another build.",
                "And",
                "then",
                "Hidden?",
                "Now",
            ],
        )
        self.assertEqual(passage.word_count, 15)
        self.assertEqual(passage.events[1].source.line, 4)
        self.assertEqual(passage.events[1].source.path, "draft.md")
        self.assertEqual(len(passage.gaps), 3)
        for gap, line, phrase in zip(
            passage.gaps, (6, 6, 7), ("@(missing)", "@(pause eight seconds)", "@(play")
        ):
            self.assertIn(f"draft.md:{line}", gap)
            self.assertIn(phrase, gap)
            self.assertIn("Use @(", gap)

    def test_legacy_cues_are_an_opt_in_and_keep_parenthetical_speech(self):

        source = """## @one
We start (with the result). (advance) (→) (play) More.
(pause 8s) (wait for video) (Deep breath, drink water)
"""
        default = parse_performance(SLIDES, source).passages[0]
        self.assertTrue(all(event.kind == "speech" for event in default.events))
        self.assertEqual(default.word_count, 17)
        legacy = parse_performance(SLIDES, source, legacy_cues=True).passages[0]
        self.assertEqual(
            [event.kind for event in legacy.events],
            ["speech", "advance", "advance", "play", "speech", "pause", "wait-for-video"],
        )
        self.assertEqual(legacy.word_count, 6)
        self.assertEqual(legacy.events[0].text, "We start (with the result).")
        self.assertEqual(legacy.events[-2].seconds, 8)
        self.assertIn("review", " ".join(legacy.gaps).lower())

    def test_incomplete_text_cannot_turn_into_an_estimate(self):
        result = parse_performance(
            SLIDES,
            """## @one
### Talking points
The first result. TODO: Confirm the rest.
## @two
@(play)
""",
        )
        first, movie = result.passages[:2]
        self.assertEqual(first.word_count, 3)
        self.assertEqual(first.status, "incomplete")
        self.assertEqual(movie.status, "incomplete")

    def test_legacy_stage_directions_are_reviewed_without_guessing_a_duration(self):
        script = """## @one
Start (at the dotted line). (Take a deep breath, then sip water) Continue.
"""
        default = parse_performance(SLIDES, script).passages[0]
        self.assertEqual(default.status, "complete")
        self.assertEqual(default.word_count, 13)
        legacy = parse_performance(SLIDES, script, legacy_cues=True).passages[0]
        self.assertEqual(legacy.word_count, 6)
        self.assertEqual([event.kind for event in legacy.events], ["speech", "speech"])
        self.assertEqual(legacy.status, "incomplete")
        self.assertIn("review", legacy.gaps[0])

    def test_inline_transitions_surround_prose_and_ambiguous_notes(self):

        slides = """# One
<!--
FIGURE: Show the audience the image.
-->
<!--
SPEAKER NOTES
- @(play) Give everyone five seconds to look in silence.
- The red part may be a talking point.
TRANSITION OUT: Let's see what happens.
TIME: 00:00–00:30
SOURCE: A private note.
TRANSITION IN: Watch the red part.
-->
---
# Two
<!--
SPEAKER NOTES
We will observe the trace for ten seconds.
TRANSITION IN: Here is the trace.
TRANSITION OUT: Here comes the result.
-->
"""
        first, second = parse_performance(slides, slides_source="source.md").passages
        self.assertEqual((first.source.path, first.source.line), ("source.md", 5))
        self.assertEqual([event.kind for event in first.events], ["speech", "play", "speech"])
        self.assertEqual(first.events[0].text, "Watch the red part.")
        self.assertEqual(first.events[-1].text, "Let's see what happens.")
        self.assertEqual(first.word_count, 8)
        self.assertEqual(first.status, "incomplete")
        self.assertIn("wait", " ".join(first.gaps).lower())
        self.assertIn("outline", " ".join(first.gaps).lower())
        self.assertEqual(
            [event.text for event in second.events],
            [
                "Here is the trace.",
                "We will observe the trace for ten seconds.",
                "Here comes the result.",
            ],
        )
        self.assertEqual(second.status, "complete")

    def test_only_speaker_labels_identify_inline_prose(self):
        slides = """# One
<!-- These are private layout notes. -->
<!-- FIGURE: An image of a tree. -->
<!--
This introduction is for the author.

TRANSITION IN: Here is the tree.
-->
---
# Two
<!-- An undocumented note can be important to the author. -->
"""
        one, two = parse_performance(slides).passages
        self.assertEqual(one.events[0].text, "Here is the tree.")
        self.assertEqual(one.word_count, 4)
        self.assertEqual(two.status, "missing")
        scripted = parse_performance(slides, "## @one..two\nHere are two slides.\n")
        self.assertEqual(len(scripted.warnings), 1)
        self.assertIn("slide 'one': inline notes suppressed", scripted.warnings[0])

    def test_todos_and_directions_in_draft_do_not_count_as_speech(self):

        performance = parse_performance(
            SLIDES,
            """## @one
We can say this. [TODO: check the source]

TODO: Draft the comparison.
The second line is drafting guidance.

FIGURE: Show the diagram.
DIRECTION: @(play) Wait for the end of the movie.

We're done — really.
## @two
- Something to explain.
- Revisit this example.
""",
        )
        first, second, *_ = performance.passages
        self.assertEqual(first.word_count, 7)
        self.assertEqual([event.kind for event in first.events], ["speech", "play", "speech"])
        self.assertEqual(first.status, "incomplete")
        self.assertIn("TODO", " ".join(first.gaps))
        self.assertIn("wait", " ".join(first.gaps).lower())
        self.assertEqual(second.word_count, 0)
        self.assertEqual(second.status, "incomplete")
        self.assertTrue(second.gaps)


class TestMixedNotesCompilation(unittest.TestCase):
    SLIDES = """# One
<!-- _class: figure -->
<!--
SPEAKER NOTES
The original line on slide one.
-->
---
# Two
<!--
SPEAKER NOTES
The existing line on slide two.
-->
---
# Three
<!--
SPEAKER NOTES
The untouched words on slide three.
-->
---
# Four
<!--
SPEAKER NOTES
The original line on slide four.
-->
"""
    SCRIPT = """## @one
The replacement sentence.
## @two
TODO: Draft the next idea.
## @four
The provisional sentence.

TODO: Finish this explanation.
"""

    def compile(self, script, *args):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            slides_path = directory / "slides.md"
            slides_path.write_text(self.SLIDES)
            script_path = directory / "script.md"
            script_path.write_text(script)
            output_path = directory / "output.md"
            result = subprocess.run(
                [
                    "uv",
                    "run",
                    str(TOOLS / "compile.py"),
                    "--slides",
                    str(slides_path),
                    "--script",
                    str(script_path),
                    "--output",
                    str(output_path),
                    *args,
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            return output_path.read_text(), result.stderr

    def test_opt_in_compiler_and_extractor_preserve_drafts_and_uncovered_notes(self):
        compiled, warnings = self.compile(self.SCRIPT, "--mixed-notes")
        self.assertIn("The replacement sentence.", compiled)
        self.assertNotIn("The original line on slide one.", compiled)
        self.assertIn("The existing line on slide two.", compiled)
        self.assertIn("The untouched words on slide three.", compiled)
        self.assertIn("The original line on slide four.", compiled)
        self.assertNotIn("The provisional sentence.", compiled)
        self.assertNotIn("TODO:", compiled)
        self.assertIn("<!-- _class: figure -->", compiled)
        self.assertIn("conflict", warnings.lower())
        report = parse_performance(self.SLIDES, self.SCRIPT, mixed_notes=True)
        one, two, three, four = report.passages
        self.assertEqual(one.source.path, "script.md")
        self.assertEqual(two.events[0].text, "The existing line on slide two.")
        self.assertEqual(two.status, "complete")
        self.assertEqual(three.events[0].text, "The untouched words on slide three.")
        self.assertEqual(four.events[0].text, "The original line on slide four.")
        self.assertEqual(four.status, "incomplete")
        self.assertTrue(four.gaps)

    def test_default_uses_routed_notes_and_no_block_compilation_is_verbatim(self):
        self.assertEqual(self.compile("")[0], self.SLIDES)
        self.assertEqual(self.compile("", "--mixed-notes")[0], self.SLIDES)
        compiled, _ = self.compile(self.SCRIPT)
        self.assertIn("TODO: Draft the next idea.", compiled)
        self.assertIn("The provisional sentence.", compiled)
        self.assertNotIn("SPEAKER NOTES", compiled)
        report = parse_performance(self.SLIDES, self.SCRIPT)
        one, two, three, four = report.passages
        self.assertEqual(one.word_count, 3)
        self.assertEqual(two.word_count, 0)
        self.assertTrue(two.gaps)
        self.assertEqual(three.status, "missing")
        self.assertEqual(four.word_count, 3)
        self.assertIn("suppressed", " ".join(report.warnings))

    def test_a_draft_on_a_shared_block_preserves_inline_notes_on_covered_reveals(self):
        script = """## @two..four
This is the first draft.

TODO: Continue the shared passage.
"""
        compiled, warnings = self.compile(script, "--mixed-notes")
        self.assertNotIn("This is the first draft.", compiled)
        self.assertIn("The original line on slide four.", compiled)
        self.assertIn("conflict", warnings.lower())
        _, *covered = parse_performance(self.SLIDES, script, mixed_notes=True).passages
        self.assertEqual([p.slide_ids for p in covered], [("two",), ("three",), ("four",)])
        self.assertTrue(all(p.status == "incomplete" and p.gaps for p in covered))

    def test_mixed_todo_preserves_unlabeled_notes_without_guessing_speech(self):
        self.SLIDES = "# One\n<!--Keep this private reminder available.-->"
        draft = "## @one\nTODO: Finish."
        compiled, _ = self.compile(draft, "--mixed-notes")
        self.assertIn("Keep this private reminder available.", compiled)
        report = parse_performance(self.SLIDES, draft, mixed_notes=True)
        self.assertEqual(report.passages[0].word_count, 0)
        self.assertTrue(report.passages[0].gaps)

    def test_existing_route_repeats_notes_verbatim_across_selected_slides(self):
        slides, _ = parse_slides(SLIDES)
        script, _ = parse_script("## @two..four, @one\n<!-- @ private -->\n\nOriginal text.")
        self.assertEqual(
            route(slides, script),
            (
                {
                    "one": "Original text.",
                    "two": "Original text.",
                    "three": "Original text.",
                    "four": "Original text.",
                },
                [],
            ),
        )


if __name__ == "__main__":
    unittest.main()
