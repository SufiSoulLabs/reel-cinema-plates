---
name: carry-forward
description: "Settled lessons, tool verdicts and a project starter carried over from earlier work. Use at the start of any new repository or project, before researching tools, models, repos or best practices, before choosing how to work with this owner, and whenever the work involves video, 3D, Blender, AI image or video generation, Colab or rented GPUs. Also use when asked to start a new repo, reuse past lessons, or record a new lesson for next time."
---
# Carry forward

These lessons cost real time. **Start from them. Do not research, re-test or re-argue them** unless the world has changed (a new version, a new licence, a failed check). New lessons are welcome; old ones are not to be paid for twice.

## At the start of a project
1. Read "Working with this owner" below.
2. Read the reference that fits:
   - film, 3D, animation, AI pictures or video: [references/film.md](references/film.md)
   - Colab, rented GPUs, GitHub, FFmpeg, tests: [references/engineering.md](references/engineering.md)
   - looking for a tool, model, repo or skill: [references/sources.md](references/sources.md) **first**, then search only for what is missing or newer than its date
3. Set up the repo: `python scripts/start_project.py TARGET --name "Project" --purpose "One sentence"`. Add `--film` to bring the working film tools too. It never overwrites a file.

## Working with this owner
- **The handbook is the project's memory.** Purpose, taste, rules, what failed and why, and where the work stands. A stranger should be able to carry on from the repo alone. Update it at the end of every session.
- **Ask what the project is for, and read its handbook, before improving anything.** Polishing the wrong goal wastes the work.
- **Run the real thing, end to end.** Passing tests are not proof. Show the actual result.
- **Lasting, general fixes.** No overfitting to the example in front of you: try a fix on several unlike cases. Turn each lesson into a check, a test or one written rule.
- **Keep going while progress is possible.** Do independent work while something renders. Ask for all needed permissions together.
- **Plain words.** No jargon. Say what is seen and heard, show pictures early, give one recommendation, and be honest about what is weak.
- **As beautiful and cinematic as possible, always,** for anything visual.
- **When the owner names a film scene, repeat back what happens in it in one sentence and wait for a yes before building.** A whole film was once built on the wrong scene.
- **Judge by feel.** Short, blunt reactions from the owner are precise: find the cause in the build, not just the prompt.
- **Never lose something they liked.** Save every good result, and what made it, in the repo the same day.
- **Ask before** merging to `main`, spending beyond an agreed budget, accepting licence terms, or making anything public.

## Recording a new lesson
Add it to the project handbook at once. If it would help a different project, also add one line to the matching reference here, in the source repo's `carry-forward/` folder, raise the version in `plugin.json`, and save the plugin to the owner's account again. Replace an old line when it is proved wrong; do not stack contradictions. Never put personal details, keys or addresses here.
