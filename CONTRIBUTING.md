# Contributing to JudgeSense

There are two ways to help. The first takes about four messages to an AI assistant and needs no code. Paste this into Claude Code or Codex:

```text
Help me add one run to JudgeSense. Follow the steps for AI assistants on this page: https://github.com/rohithreddybc/judgeSense/blob/main/CONTRIBUTE_WITH_AI.md
```

<!-- community:start -->
### Contributors

**2 people have joined so far. 28 more to reach our first goal of 30.**

| | Person | University or company | Added |
|---|---|---|---|
| <img src="https://github.com/borasarii.png?size=64" width="32" alt=""> | [borasarii](https://github.com/borasarii) |  | [code or docs #16](https://github.com/rohithreddybc/judgeSense/pull/16) |
| <img src="https://github.com/beartester34.png?size=64" width="32" alt=""> | [beartester34](https://github.com/beartester34) | firstlightdog.com | [run #15](https://github.com/rohithreddybc/judgeSense/pull/15) |
| | **You?** | | [Add a run](CONTRIBUTE_WITH_AI.md) |

### Leaderboard

A model gets its score once 4 different shares are in. One person can add one share in a few minutes.

| Model | Shares in | Still needed for a score | Run by |
|---|---|---|---|
| haiku (claude) | 1 of 10 | 3 | rohithreddybc |
| qwen3:8b | 1 of 10 | 3 | beartester34 |

[Full leaderboard](community/LEADERBOARD.md) · [Everything merged](community/MERGES.md) · [All credits](community/CONTRIBUTORS.md)
<!-- community:end -->

## Add a judge result

Follow [CONTRIBUTE_WITH_AI.md](CONTRIBUTE_WITH_AI.md). You run one share of 50 items through an assistant app or a free local model, and the result goes on the [community leaderboard](community/LEADERBOARD.md) once the automatic checks pass.

Three rules keep the results useful:

- **Submit what the model said.** Don't edit, fill in or select replies. If a run went badly, submit it as it is or don't submit it.
- **One share is enough.** Repeating a share someone else has done also helps, because it shows whether the result holds up.
- **Use your own GitHub account.** Your name goes on the run.

Community runs are kept apart from the paper's results. They are exploratory, and settings differ between contributors.

## Change the code or the docs

1. Pick an [open issue](https://github.com/rohithreddybc/judgeSense/issues) and comment that you are working on it, or open one describing the change.
2. Fork the repository and create a branch from `main`.
3. Install what the tests need and run them:
   ```bash
   pip install numpy scipy scikit-learn pytest "inspect-ai>=0.3.298"
   python -m pytest tests/ -q --ignore=tests/test_factuality_jss.py --ignore=tests/test_pair_overlap.py --ignore=tests/test_per_template.py --ignore=tests/test_t4_audit.py
   ```
   The four ignored files need raw API outputs that are not in the repository.
4. Open a pull request that says what changed and how you checked it. A maintainer reviews all code by hand.

Please leave `data/`, `src/`, `paper/`, the pre-registration documents and `ERRATA.md` as they are. Running studies depend on their exact contents, so changes there are declined automatically. If you find a mistake in one of them, open an issue. Those reports are very welcome.

## Report a problem

Search the [existing issues](https://github.com/rohithreddybc/judgeSense/issues) first. Include the steps, what you expected, what happened, and your Python version.

## Credit

Everyone whose work is merged is listed in [community/CONTRIBUTORS.md](community/CONTRIBUTORS.md) with the university and company they chose to give. Being listed there is not paper authorship.

## Using AI tools

AI help is fine for running shares, writing code and writing docs. You are responsible for what you submit, so read it before you send it.

## License

Code contributions are licensed under the [MIT License](LICENSE). Community results are released under CC BY 4.0, like the dataset.
