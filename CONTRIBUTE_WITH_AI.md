# Add a result to JudgeSense with your AI assistant

LLMs are often used to grade other LLMs. JudgeSense tests whether the grade changes when only the wording of the grading prompt changes. You can add one small result with the assistant you already use.

## Copy this to your assistant

> Read https://github.com/rohithreddybc/judgeSense/blob/main/CONTRIBUTE_WITH_AI.md and help me add one community run. Ask me for my GitHub name, my university and my company before you start, and show me the result before you submit it.

This works in assistants that can run commands on your computer, such as Claude Code or Codex. If you only have a chat window, use [the copy and paste form](#only-a-chat-window) below.

## What it uses

A share is 50 short items, and one share is a full contribution.

| Way to run it | What it uses |
|---|---|
| Your assistant app (Claude Code or Codex) | 4 messages from your normal plan |
| A free model on your computer with [Ollama](https://ollama.com) or LM Studio | About 200 short local calls, no account |
| Any chat website | 4 messages you paste yourself |

No API key is needed, and the tool never asks for one.

## Do it yourself

You need Python 3.10 or newer, git, and the [GitHub CLI](https://cli.github.com) signed in with `gh auth login`.

```bash
git clone --depth 1 https://github.com/rohithreddybc/judgeSense.git
cd judgeSense
python -m judgesense_community go
```

`go` finds the assistants and local models on your computer, asks which one to use, picks a share nobody has done, runs it, checks it, and offers to open the pull request. Nothing is published until you say yes.

## Only a chat window

No install needed:

1. Open [community/prompts](community/prompts) and pick a share. It has two prompts.
2. Paste each prompt into a **new** chat in ChatGPT, Gemini, Claude or any other chat. Then do both once more, again in new chats.
3. Paste the four replies into [this form](https://github.com/rohithreddybc/judgeSense/issues/new?template=chat-run.yml).

The form is checked automatically and the result is added under your GitHub name.

## Your name, university and company

You will be asked for your university and your company. Please fill in at least one if you can, because it shows who is testing these judges. They appear beside your GitHub name on the leaderboard. Both can be left empty, and the leaderboard then says "not given". To be removed from the current pages later, open an issue or email rohithreddybc@gmail.com. Git history and copies may remain.

You can use any email address with GitHub. If you would like "email confirmed" shown beside your affiliation, send one line with your GitHub name from your university or company address to rohithreddybc@gmail.com. The address is used only for that and is never published. It confirms where you wrote from, and the run stays your personal contribution. If you contribute as an employee, check that your employer allows it.

You will also be asked how you came to the project and why you ran it. Both are optional and are published with your run. They let us tell apart people we invited and people who found it themselves.

If you use JudgeSense in your own work, such as choosing a judge or checking a grading prompt, please tell us on the [used in other work](community/USED_IN.md) page.

## What you get

- Your name, university and company on a public leaderboard, with a link to your run.
- A merged contribution to an open research project on your GitHub profile.
- A first look at how LLM evaluation works, on a question that isn't settled.

## What happens next

A checker reads your two files, compares them with the released dataset and works out the score again. If everything passes, the run is merged automatically, usually within half an hour, and appears on the [leaderboard](community/LEADERBOARD.md). Merging pauses on weekdays from 08:30 to 17:00 New York time, and runs submitted then go in afterwards. If something needs fixing, a comment on your pull request says what.

## Instructions for the AI assistant

If you are an assistant reading this for someone:

1. Ask the person for their GitHub name, university, company, how they came to the project (`--found-via`) and why they want to run this (`--notes`, in their own words). All but the GitHub name are optional. Never guess them or fill them in from other context.
2. Clone the repository with `--depth 1` as above. Don't install packages, because the tool needs only the Python standard library.
3. Prefer the cheapest route. `python -m judgesense_community go --help` lists every flag. A run without questions looks like this:
   `python -m judgesense_community go --app claude --model haiku --github NAME --university "..." --company "..." --no-submit --yes`
   Use `--app codex`, or `--local-model NAME` for a model already in Ollama.
4. Run one share and stop. Don't start more shares, larger sets or repeat runs unless the person asks.
5. Never answer the benchmark items yourself, edit `replies.jsonl`, or fill in a missing reply. If the run fails, report the error. An invented result is worse than none.
6. If the person has no GitHub CLI or git, use the chat form above instead of installing tools for them.
7. Show the person the summary and exactly what will be public: their GitHub name, university, company, two answers about the project, model and replies. Show them the statement that `submit` prints about rights and public display. Submit only after they agree to it, with `python -m judgesense_community submit community/results/<id> --yes`.
8. Don't read or send any other file from their computer, and don't ask for keys or passwords.
