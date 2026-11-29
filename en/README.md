# AI for CSMs · portfolio health score with z-scores

[🇧🇷 Português](../ptbr/README.md) · 🇺🇸 English

From a CRM export to the list of accounts to act on this week. A notebook that teaches the method step by step and a Claude skill that does it all for you: it finds the accounts that are off the curve and proposes an action for each one.

By [@thesubz.ai](https://www.instagram.com/thesubz.ai). All data in this repository is fictional.

## Start here: pick a path

| path | what you get | you need | time |
|---|---|---|---|
| **[A. Claude.ai](#a-use-it-in-claudeai-nothing-to-install)** | your portfolio analyzed, with an action plan | a Claude account | 2 min |
| **[B. Google Colab](#b-see-the-step-by-step-in-google-colab)** | the step by step running in your browser | a Google account | 1 min |
| **[C. Your computer](#c-run-it-on-your-computer)** | notebook and skill locally (Claude Code) | Python | 5 min |

### A. Use it in Claude.ai (nothing to install)

1. Download the skill: **[subz-portfolio.zip](https://github.com/thesubz/AI-for-CSMs/raw/main/en/subz-portfolio.zip)** (no need to unzip it).
2. In Claude, go to **Settings › Capabilities** and turn on **Code execution and file creation** (in the newer layout: *Create and edit files*).
3. Go to **Customize › Skills**, click **+**, then **Create skill › Upload a skill**, and upload the `.zip`.
4. Open a new conversation and say:
   - *"run the portfolio analysis on the sample data"* to see it working with 30 fictional accounts;
   - *"I want to analyze my portfolio"* and attach your exports (Excel or CSV). The skill asks for whatever it needs.

Menu names may change; the official guide is at [support.claude.com](https://support.claude.com/en/articles/12512180-use-skills-in-claude). On Team and Enterprise plans, an admin may need to enable Skills first.

**What to export from your tools** (whatever you have; the analysis runs with what exists):

| source | columns |
|---|---|
| **CRM** (one row per account) | account ID, name, MRR, renewal date, plan |
| **Usage** (product or CRM) | logins or events in the last 30 days and the 30 days before, active features |
| **Support** (report by account) | open tickets, high priority tickets, average resolution time |

The sources are joined by account ID, so it needs to be the same in all of them. See a [sample skill response](.claude/skills/subz-portfolio/examples/example_response.md).

### B. See the step by step in Google Colab

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/thesubz/AI-for-CSMs/blob/main/en/health_score_step_by_step.ipynb)

Click the button and use the menu **Runtime › Run all**. The notebook downloads the sample data on its own. To use your own data, upload your Excel files to the `data/` folder (folder icon, on the left) and adjust the column names in step 2.

| step | what it does |
|---|---|
| 1. Load | reads `data/crm_export.xlsx` and `data/tickets.xlsx` |
| 2. Clean | renames columns, standardizes IDs, converts `$4,200.00` and `01/15/2027`, drops duplicates |
| 3. Join | `merge` CRM + tickets (an account with no tickets becomes 0) |
| 4. Metrics | usage change and days to renewal |
| 5. Z-score | one z per signal, all with "positive = worse" |
| 6. Weighted average | editable weights → `z_risk` → 0 to 100 health score |
| 7. Decision | green / yellow / red, main driver, act this week |
| 8. List | portfolio sorted by risk, exported to `results/` |
| 9. Next step | a prompt for Claude to analyze the list |

Result with the sample data: **8 of 30 accounts in red, $46,450 in MRR at risk**, all renewing within the next 75 days.

### C. Run it on your computer

Download the repository (green **Code › Download ZIP** button on GitHub, or `git clone https://github.com/thesubz/AI-for-CSMs.git`) and, in a terminal:

```bash
cd AI-for-CSMs/en
python -m pip install -r requirements.txt
python -m notebook health_score_step_by_step.ipynb
```

**With Claude Code:** open Claude Code inside the `en/` folder and ask *"analyze my portfolio"*. The skill is in `.claude/skills/subz-portfolio/` and loads on its own. To use it in any folder, copy that folder to `~/.claude/skills/`.

To test just the math, without Claude, from inside the `en/` folder:

```bash
python .claude/skills/subz-portfolio/scripts/health_score.py run --config .claude/skills/subz-portfolio/examples/config_example.json
```

## The method in one line

For each risk signal (usage drop, low adoption, open tickets, urgent tickets, slow support), the **z-score** measures how far the account is from the portfolio average. The **weighted average** of those z's is the account's risk, which becomes a **health score** from 0 to 100 (50 = typical account). Red + renewal within 75 days = **act this week**.

```
Excel ──► clean ──► join ──► z-score per signal ──► weighted average ──► health score ──► decision ──► list
```

The skill does the same math and runs the conversation: it finds your exports, confirms the columns with you, asks about the weights (*"want more weight on tickets?"*), runs the score and proposes one action per account, with each account's numbers.

## What's in this folder

```
en/
├── subz-portfolio.zip                 the skill, ready to upload to Claude.ai
├── health_score_step_by_step.ipynb    step-by-step notebook
├── data/                              fictional exports (CRM and tickets, in Excel)
├── requirements.txt
├── .claude/skills/subz-portfolio/     the skill (same content as the .zip)
│   ├── SKILL.md                       the playbook Claude follows
│   ├── scripts/health_score.py        the math (inspect + run)
│   ├── references/playbook.md         actions by risk driver
│   └── examples/                      sample data, config and response
└── results/                           created when you run it (not in git)
```

## Caveats

- The health score is a **priority thermometer relative to your portfolio**, not a churn prediction. It compares accounts with each other: if the whole portfolio is in bad shape, the z-score won't show it.
- With fewer than 10 accounts the z-score swings a lot.
- In Claude.ai, the files you attach go into your conversation with Claude; check your company's policy before using real customer data. In the notebook and in Claude Code, the math runs on your computer.
- Don't upload real exports to this repository.
