# Keeping Your Branch Up to Date With `main` (Avoiding Merge Conflicts)

You are working on a branch `X`. Meanwhile, `main` on the remote (`origin/main`) has changed
(other people merged their work). This guide tells you exactly what to run **locally** so that
`X` stays in sync with `main` and you catch conflicts early — on your machine — instead of at
merge-request time.

> Golden rule: **integrate `main` into your branch often** (at least daily, and always before
> opening or updating a merge request). Small, frequent updates almost never conflict; large,
> delayed ones usually do.

---

## Recommended workflow (rebase — keeps history clean)

1. **Save your current work so your working tree is clean.** Either commit it:

```bash
git add -A
git commit -m "WIP: my changes on X"
```

   …or temporarily shelve it:

```bash
git stash push -m "wip on X"
```

2. **Download the latest state of the remote** (this updates `origin/main` locally but changes nothing in your files yet):

```bash
git fetch origin
```

3. **Make sure you are on your branch `X`:**

```bash
git switch X
```

4. **Replay your branch on top of the latest `main`:**

```bash
git rebase origin/main
```

5. **If Git reports conflicts, fix them now** (this is the whole point — you resolve them locally, not in the MR):
   - Open each file Git lists, resolve the `<<<<<<<` / `=======` / `>>>>>>>` markers.
   - Mark each fixed file as resolved and continue:

```bash
git add <resolved-file>
git rebase --continue
```

   - Repeat until the rebase finishes. To bail out and return to how things were before the rebase:

```bash
git rebase --abort
```

6. **If you stashed in step 1, bring your changes back:**

```bash
git stash pop
```

7. **Build / run the tests** to confirm nothing broke after integrating `main`.

8. **Push your updated branch.** Because a rebase rewrites your branch's commits, use a *safe* force push:

```bash
git push --force-with-lease
```

   (Use a plain `git push` only if you had never pushed `X` before.)

---

## Alternative workflow (merge — no history rewrite, no force push)

Use this if you prefer not to rewrite history or your team standard is merge-based.

1. Commit or stash your work so the tree is clean (same as step 1 above).
2. Download the latest remote state:

```bash
git fetch origin
```

3. Switch to your branch:

```bash
git switch X
```

4. Merge the latest `main` into `X`:

```bash
git merge origin/main
```

5. Resolve any conflicts, then complete the merge:

```bash
git add <resolved-file>
git commit
```

6. Build / test, then push normally (no force needed):

```bash
git push
```

---

## Quick reference (rebase, clean tree)

```bash
git fetch origin
git switch X
git rebase origin/main
# resolve conflicts -> git add <file> -> git rebase --continue
git push --force-with-lease
```

## Tips to minimize conflicts

1. Integrate `main` frequently — don't let your branch drift for days.
2. Keep branches small and focused; short-lived branches conflict less.
3. Pull/rebase **before** you start a new chunk of work each day and **before** opening/refreshing an MR.
4. Never rebase (rewrite) a branch other people are actively committing to; coordinate first.
5. `git push --force-with-lease` (not `--force`) so you never clobber a teammate's pushed work by accident.
6. If a rebase gets messy, `git rebase --abort` returns you to safety — nothing is lost.
