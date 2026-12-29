# Add a result to JudgeSense with your AI assistant

LLMs are often used to grade other LLMs. JudgeSense tests whether the grade changes when only the wording of the grading prompt changes. You can add one small result with the assistant you already use.

## Copy this to your assistant

> Help me add one run to JudgeSense. Follow the steps for AI assistants on this page: https://github.com/rohithreddybc/judgeSense/blob/main/CONTRIBUTE_WITH_AI.md

An assistant that can run commands on your computer, such as Claude Code or Codex, does the whole run and asks you before it publishes anything. A chat website such as ChatGPT or Gemini gives you the links for [the copy and paste form](#only-a-chat-window).

## What it uses

A share is 50 short items, and one share is a full contribution. Any model counts, including one that's already on the leaderboard. A second person running the same model shows whether the result holds up.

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

Your university and company are optional. Please give at least one if you can, because it shows who is testing these judges. They appear beside your GitHub name on the leaderboard. If you leave them out, it says "not given". To be removed from the current pages later, open an issue or email rohithreddybc@gmail.com. Git history and copies may remain.

You can use any email address with GitHub. If you would like "email confirmed" shown beside your affiliation, send one line with your GitHub name from your university or company address to rohithreddybc@gmail.com. The address is used only for that and is never published. It confirms where you wrote from, and the run stays your personal contribution. If you contribute as an employee, check that your employer allows it.

If you use JudgeSense in your own work, such as choosing a judge or checking a grading prompt, please tell us on the [used in other work](community/USED_IN.md) page.

## What you get

- Your name, university and company on a public leaderboard, with a link to your run.
- A merged contribution to an open research project on your GitHub profile.
- A first look at how LLM evaluation works, on a question that isn't settled.

## What happens next

A checker reads your two files, compares them with the released dataset and works out the score again. If everything passes, the run is merged automatically, often within minutes, and appears on the [leaderboard](community/LEADERBOARD.md). Merging pauses on weekdays from 08:30 to 17:00 New York time, and runs submitted then go in afterwards. If something needs fixing, a comment on your pull request says what.

## Steps for AI assistants

If you are an assistant helping someone add a run, first check whether you can run commands on their computer.

**If you can run commands:**

1. Ask one question: "Which university or company should appear beside your name? You can skip this." Get their GitHub name from `gh api user --jq .login`, and ask for it only if that fails. Never guess an affiliation or take one from other context.
2. Clone the repository with `git clone --depth 1 https://github.com/rohithreddybc/judgeSense.git`. If git is missing, download https://github.com/rohithreddybc/judgeSense/archive/refs/heads/main.zip instead. Don't install packages, because the tool needs only the Python standard library.
3. Inside that folder, run one share with the cheapest route and stop:
   `python -m judgesense_community go --app claude --model haiku --github NAME --university "..." --company "..." --ai-assistance full --no-submit --yes`
   Leave out any flag the person skipped. Use `--app codex` in Codex, or `--local-model NAME` for a model already in Ollama. The tool picks the share. Don't start more runs unless the person asks.
4. Show the person the summary, what will be public (their GitHub name, university, company, model and replies) and this statement: "I have the right to submit this run, and it can be published under CC BY 4.0. I agree that my GitHub name and any affiliation I entered are shown publicly. To be removed from the current pages, I can open an issue or email rohithreddybc@gmail.com. Git history and copies may remain."
5. After they agree, run `python -m judgesense_community submit community/results/<id> --yes` and give them the pull request link. If the GitHub CLI is missing or signed out, don't install it. Give them https://github.com/rohithreddybc/judgeSense/upload/main/community/results and the path of the run folder, which they drag onto that page before pressing "Propose changes" and then "Create pull request".

**If you only have a chat window:**

1. Pick a share from 1 to 10 at random and write it with two digits, such as 03.
2. Give the person both prompt links, with the share filled in:
   `https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/prompts/share-03/prompt-1.txt`
   `https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/prompts/share-03/prompt-2.txt`
3. Tell them to paste each prompt into a new chat, twice each, so four new chats in all. This chat can't be used for it, because earlier messages would affect the answers.
4. Give them the form with the app and model filled in, and remind them which share to choose:
   `https://github.com/rohithreddybc/judgeSense/issues/new?template=chat-run.yml&app=ChatGPT&model=MODEL`

**In both cases:** never answer the benchmark items yourself, edit `replies.jsonl`, or fill in a missing reply. If a run fails, report the error, because an invented result is worse than none. Don't read or send any other file from the person's computer, and don't ask for keys or passwords.
