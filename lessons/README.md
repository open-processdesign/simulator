# Guided lessons

Each `*.lesson.json` file is a short lesson on one of the files in `examples/`: predict, run, compare, explain.

- `example`: the flowsheet the lesson opens. Every step starts from it, not from the step before.
- `steps[].change`: one input with its new value in SI units. `kind` is `unit` (a specification) or `stream` (a feed state).
- `steps[].watch`: the result to look at.
- `steps[].question`, `steps[].explain`: English and Turkish text.
- `steps[].answer`: `increase`, `decrease` or `same` (less than 0.5 % change).

`engine/tests/test_lessons.py` runs every step and fails if the engine disagrees with the answer.
Do not write calculated values into the text; the app shows them from the run.
