# Message to Agent A (Track A): get back to one session, everything pushed

This continues `AGENT_A_PROMPT_NOV.md` and the later messages. Do this **before** any other work.

## What the owner's planner found on the lab PC (18 Nov, about 15:05 IST)

- GitHub `main` was last seen at `dac5ba5` (16 Nov). Nothing has been pushed since.
- `Desktop\bima-sahayak` (main): 1 unpushed commit, `dd92d9e` ("Correct the mutant claim … parked"). It also has `tools/r6/annotator_a.json` and `annotator_a_NOTES.md` untracked. Track B has already committed both in its branch, so delete these two copies here rather than committing them.
- `data/raw` and `data/processed` show as untracked here. They are junctions, and the `.gitignore` patterns `data/raw/` and `data/processed/` only match directories. Add `data/raw` and `data/processed` without the slash.
- **There is a second Track A workspace:** `Desktop\bima-A7`. It is a git worktree of the data checkout (`Minor Project_DakshAmey`), not of `bima-sahayak`, on branch `trackA/a7-ulip`, which sits at `dac5ba5` with no commits. It holds uncommitted A7 work: a new `src/bima/ulip/` from 09:30 UTC today, plus touched `web/` files. The owner decided on 12 Nov that there is **one Track A session, in `Desktop\bima-sahayak`**.

## Do this, in order

1. **If you are the session in `bima-A7`:** commit the A7 work there, on `trackA/a7-ulip`, as WIP if tests fail, and push that branch. Then stop: tell the owner you've stopped, and close this session.
2. **If you are the session in `bima-sahayak`:**
   1. Fix the `.gitignore` lines and delete the two untracked R6 copies.
   2. Pull with `--ff-only` and push `dd92d9e`.
   3. Fetch `trackA/a7-ulip` once it is pushed, and merge it into `main` here. Run the full suite, ruff and the bug reverts, then push.
   4. Remove the worktree from the data checkout: `git -C "C:\Users\dc163\Desktop\Minor Project_DakshAmey" worktree remove ..\bima-A7`. Check that nothing uncommitted is left first.
   5. Update the progress page and the build log. Say in a line which session did what, and why there were two.
3. Then continue the queue. A1 (advisor, explainer, voice) comes before A7, per the November prompt. If A7 is half done, finish it to a commit point, then do A1.
4. Hand-check results (C2, C7) land as described in the hand-checks message. Push after every commit from now on, so the owner and Track B see the same `main`.

## Report back

- The commit hashes pushed.
- `git status` for `bima-sahayak`, clean.
- `git worktree list` from the data checkout, showing `bima-A7` gone.
- What A7 work existed and where it now is.
