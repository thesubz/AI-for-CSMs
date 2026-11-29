# AI for CSMs · portfolio health score with z-scores

[🇧🇷 Português](../ptbr/README.md) · 🇺🇸 English

Everything you need is in this folder (`en/`): the notebook, the sample data and the skill.

From a CRM export to the list of accounts to act on this week, two ways:

1. **Learn the method:** a Jupyter Notebook that does it all step by step in pandas.
2. **Automate it:** a Claude skill that does the same math while guiding you, then analyzes the accounts and proposes actions.

By [@thesubz.ai](https://www.instagram.com/thesubz.ai). All data in this repository is fictional.

## The method in one line

For each risk signal (usage drop, low adoption, open tickets, urgent tickets, slow support), the **z-score** measures how far the account is from the portfolio average. The **weighted average** of those z's is the account's risk, which becomes a **health score** from 0 to 100 (50 = typical account). Red + renewal within 75 days = **act this week**.

```
Excel ──► clean ──► join ──► z-score per signal ──► weighted average ──► health score ──► decision ──► list
```

## 1. Notebook: [`health_score_step_by_step.ipynb`](health_score_step_by_step.ipynb)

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

```bash
cd en
pip install -r requirements.txt
jupyter notebook health_score_step_by_step.ipynb
```

It also opens directly in VS Code or Google Colab (upload the `data/` folder with it).

## 2. Claude skill: [`subz-portfolio`](.claude/skills/subz-portfolio/SKILL.md)

The skill runs the conversation:

1. finds your exports (Excel or CSV) and shows the columns;
2. maps the columns to the signals and confirms with you;
3. asks about the weights ("want more weight on tickets?"), the reference date and the thresholds;
4. runs the score (`scripts/health_score.py`, same math as the notebook);
5. analyzes the at-risk accounts and proposes one action per account, with each account's numbers.

See a [sample response](.claude/skills/subz-portfolio/examples/example_response.md).

**Claude Code:** clone this repository, go into the `en/` folder, open Claude Code there and ask *"analyze my portfolio"*. The skill is already in `en/.claude/skills/` and loads on its own. To use it in any folder, copy `subz-portfolio/` to `~/.claude/skills/`.

**Claude.ai / app:** zip the `subz-portfolio/` folder and upload it in the Skills section of Claude's settings.

Want to try it without your own data? From inside the `en/` folder, the skill runs on the samples:

```bash
python .claude/skills/subz-portfolio/scripts/health_score.py run --config .claude/skills/subz-portfolio/examples/config_example.json
```

## What's in this folder

```
en/
├── health_score_step_by_step.ipynb    step-by-step notebook
├── data/                              fictional exports (CRM and tickets, in Excel)
├── requirements.txt
├── .claude/skills/subz-portfolio/
│   ├── SKILL.md                       the playbook Claude follows
│   ├── scripts/health_score.py        the math (inspect + run)
│   ├── references/playbook.md         actions by risk driver
│   └── examples/                      sample config and response
└── results/                           created when you run it (not in git)
```

## Caveats

- The health score is a **priority thermometer relative to your portfolio**, not a churn prediction. It compares accounts with each other: if the whole portfolio is in bad shape, the z-score won't show it.
- With fewer than 10 accounts the z-score swings a lot.
- Your customers' data stays on your machine. Don't upload real exports to this repository.
