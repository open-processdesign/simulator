# Guided lessons

Each `*.lesson.json` file is a short lesson on one of the files in `examples/`: predict, run, compare, explain.

- `example`: the flowsheet the lesson opens. Every step starts from it, not from the step before.
- `steps[].change`: one input with its new value in SI units. `kind` is `unit` (a specification) or `stream` (a feed state).
- `steps[].watch`: the result to look at.
- `steps[].question`, `steps[].explain`: English and Turkish text.
- `steps[].answer`: `increase`, `decrease` or `same` (less than 0.5 % change).

`engine/tests/test_lessons.py` runs every step and fails if the engine disagrees with the answer.
Do not write calculated values into the text; the app shows them from the run.

# Worked problems

Each `*.problem.json` file is an exercise with its solution by hand, shown under *Analysis → Learn → Worked problems*.

- `statement`, `note`: the exercise, and why hand and program differ. Write your own exercise or use one with an open licence; do not copy from a textbook.
- `flowsheet`: the exercise as a flowsheet.
- `steps[].equation`: what you write on paper. `steps[].value`: its result in SI units. `steps[].watch`: the same quantity in the program.

`engine/tests/test_worked_problems.py` calculates every hand solution again and compares it with the engine.
