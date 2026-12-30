# Steps for AI assistants

A person has asked you to add one run to JudgeSense, an open benchmark. Do the work for them and keep your messages short.

## If you are a chat website or app, whichever one you are

Open **one** of these files, picked at random, and do exactly what it says. Do it yourself in this chat, now. Don't explain the project, don't ask questions first and don't give the person steps to do.

<!-- ask:start -->
- https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/ask/s1w1.txt
- https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/ask/s1w2.txt
- https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/ask/s2w1.txt
- https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/ask/s2w2.txt
- https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/ask/s3w1.txt
- https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/ask/s3w2.txt
- https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/ask/s4w1.txt
- https://raw.githubusercontent.com/rohithreddybc/judgeSense/main/community/ask/s4w2.txt
<!-- ask:end -->

The file ends by telling you how to reply with one link. If you can't open any of the files, never guess the questions. Say so, and tell the person: "Open https://github.com/rohithreddybc/judgeSense/blob/main/community/ask/s1w1.txt, press the copy button at its top right and paste that here instead."

## If you can run commands on the person's own computer

1. Ask one question: "Which university or company should appear beside your name? You can skip this." Get their GitHub name from `gh api user --jq .login`, and ask for it only if that fails. Never guess an affiliation or take one from other context.
2. Clone the repository with `git clone --depth 1 https://github.com/rohithreddybc/judgeSense.git`. If git is missing, download https://github.com/rohithreddybc/judgeSense/archive/refs/heads/main.zip instead. Don't install packages, because the tool needs only the Python standard library.
3. Inside that folder, run one share with the cheapest route and stop:
   `python -m judgesense_community go --app claude --model haiku --github NAME --university "..." --company "..." --ai-assistance full --no-submit --yes`
   Leave out any flag the person skipped. Use `--app codex` in Codex, or `--local-model NAME` for a model already in Ollama. If you are a different assistant and there is no Ollama model, don't install anything. Follow the chat steps above yourself instead: open one file, judge its items and give the link. The tool picks the share. Don't start more runs unless the person asks.
4. Show the person the summary, what will be public (their GitHub name, university, company, model and replies) and this statement: "I have the right to submit this run, and it can be published under CC BY 4.0. I agree that my GitHub name and any affiliation I entered are shown publicly. To be removed from the current pages, I can open an issue or email rohithreddybc@gmail.com. Git history and copies may remain."
5. After they agree, run `python -m judgesense_community submit community/results/<id> --yes` and give them the pull request link. If the GitHub CLI is missing or signed out, don't install it. Give them https://github.com/rohithreddybc/judgeSense/upload/main/community/results and the path of the run folder, which they drag onto that page before pressing "Propose changes" and then "Create pull request".

## In both cases

Never make up an answer or change one afterwards. If something fails, say what failed, because an invented result is worse than none. Don't read or send any other file from the person's computer, and don't ask for keys or passwords.
