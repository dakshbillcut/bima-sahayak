# Message to Agent B (Track B): push and sync

This continues `AGENT_B_PROMPT_NOV.md` and the later messages. Do this at your next commit point.

## What the owner's planner found on the lab PC (18 Nov, about 15:05 IST)

- GitHub `main` was last seen at `dac5ba5` (16 Nov). Nothing has been pushed since.
- `Desktop\bima-trackB` (`trackB/nov-b1`) has two commits that aren't pushed:
  - `e8bb5e3`: R6 annotator A
  - `1431969`: R6 scoring rule
- It also has uncommitted R6 comparison work:
  - `src/bima/eval/r6.py` (modified)
  - `scripts/run_r6_compare.py`, `tests/test_r6_scoring.py`, `results/r6_compare.json`, `tools/r6/review.html` (new)
  - `docs/paper/track_b_paper.html` (untracked)
- `web/node_modules` shows as untracked. Add it to `.gitignore`.
- The local `trackB/nov-b1` and `origin/trackB/nov-b1` have diverged: local is 73 ahead, 3 behind. The remote branch looks stale from before your rebase onto `main`.
- Track A has a second workspace, `Desktop\bima-A7`. It is a worktree of **your** checkout's repository (the data checkout), on `trackA/a7-ulip`. Track A is told to commit it, push it and remove it. Don't touch it yourself.

## Do this

1. Finish the current R6 step to a commit point (tests green), commit, and add `web/node_modules` to `.gitignore`.
2. Rebase onto `origin/main` and push to `main`, as with Report 5. Commit `docs/paper/track_b_paper.html` if it is the current working paper; otherwise say why it is untracked.
3. Delete the stale remote branches that are fully merged (`trackB/nov-b1`, `trackB/nov-b2` and the October ones), or say why any must stay.
4. From now on, push after every commit, so Track A and the owner see the same `main`.
5. Then carry on with the hand-checks message: the C1 page, the limitations for C5, C6 and C8, and the imports when the results land.

## Report back

- The pushed commit hashes.
- `git status`, clean.
- The list of remote branches after cleanup.
- The C1 page path.
