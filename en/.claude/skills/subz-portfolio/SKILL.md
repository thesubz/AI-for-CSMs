---
name: subz-portfolio
description: Builds a CSM's portfolio health score from their exports (Excel or CSV) from the CRM, support and product usage, guiding the user through every choice (files, columns, signals, weights, thresholds), then analyzes the at-risk accounts and proposes an action for each one. Use when the user asks to analyze their book of business or portfolio, prioritize accounts, find accounts at risk of churn, build or tune a health score, decide where to focus before renewals, or try the analysis on sample data.
dependencies: python>=3.9, pandas>=2.0, numpy, openpyxl
---

# Subz: guided portfolio health score

You take the CSM from an exported file to an action plan. The script does the math (z-score per signal + weighted average), the same as the `health_score_step_by_step.ipynb` notebook in the repository's `en/` folder. You ask the questions, check the data and write the analysis.

The user is usually not technical. Keep it simple and don't show code unless they ask. Only ask what you can't infer from the files, and group questions into a few rounds (use the multiple-choice question tool when it exists).

It works in Claude Code (files in the user's folder) and in Claude.ai (files attached to the conversation). In Claude.ai, save everything you generate to the conversation's output folder, so the user can download it.

`SCRIPT` = `scripts/health_score.py` inside this skill's folder. It needs Python with `pandas`, `numpy` and `openpyxl`; if any is missing, install with `pip install pandas numpy openpyxl`.

## Step 1 · Find the data

**Just want to try it?** If the user wants to see the skill working or doesn't have the exports yet, offer the sample data that ships with the skill (30 fictional accounts). Run `python SCRIPT run --config <this skill's folder>/examples/config_example.json --output results/`, say in one line that the data is fictional and go straight to Step 5.

1. If the user attached files to the conversation, use those. Otherwise, ask where the exports are. If they don't know, look for `.xlsx`, `.xls` and `.csv` files in the current folder and in `data/` and show what you found.
2. The first source is the **portfolio**: one row per account (usually the CRM export). The others (tickets, usage, NPS) are joined to it by account ID.
3. If the user doesn't have the data yet, tell them what to export:
   - **CRM:** account ID, name, MRR, renewal date, plan.
   - **Usage (product or CRM):** logins or events in the last 30 days and the 30 days before, active features.
   - **Support:** report by account with open tickets, high priority tickets, average resolution time.

## Step 2 · Understand the columns

1. Run `python SCRIPT inspect <file1> <file2> ...` and read the columns, types and sample values.
2. Propose a mapping from the user's columns to the names below, in a table, and ask for confirmation. Only ask about what's ambiguous.

| name in the script | what it is | needed? |
|---|---|---|
| `account_id` | account ID, the same across all sources | yes (in every source) |
| `company` | account name | recommended |
| `mrr` | monthly recurring revenue (accepts `$4,200.00`) | recommended: MRR at risk |
| `renewal_date` | next renewal date | recommended: "act this week" |
| `usage_current`, `usage_previous` | usage in the current and previous period, same length | optional: creates `usage_change` |
| `active_features` | features in use | optional |
| `open_tickets`, `high_priority_tickets`, `avg_resolution_h` | support | optional |
| `plan`, `segment`, `csm` | text, context only | optional |
| any other numeric column (nps, active_users...) | can become a signal | optional |

3. Dates: the script reads `2027-01-15` and US `01/15/2027`. If the sample values show day first (`15/01/2027`), set `"date_format": "%d/%m/%Y"` in the config.
4. The script already strips spaces and uppercases IDs. If one source's IDs still don't match the portfolio's (different formats), stop and sort it out with the user.

## Step 3 · Define the score with the user

Explain in two sentences if the user isn't familiar: *for each signal, the z-score measures how far the account is from your portfolio's average, in standard deviations. The weighted average of the signals is the account's risk, and the health score is that risk as a 0 to 100 score (50 = typical account).*

Ask, showing the default as the recommended option:

1. **Signals and weights.** Default (redistribute proportionally any that don't exist in the data):

   | signal | column | higher is better? | weight |
   |---|---|---|---|
   | usage drop | `usage_change` | yes | 30% |
   | low adoption | `active_features` | yes | 20% |
   | open tickets | `open_tickets` | no | 15% |
   | urgent tickets | `high_priority_tickets` | no | 20% |
   | slow support | `avg_resolution_h` | no | 15% |

   Offer ready-made variations, for example "more weight on tickets" (usage 20, adoption 10, open 20, urgent 30, slow 20) or "more weight on usage" (usage 45, adoption 25, open 10, urgent 10, slow 10). Weights can be any number: the script normalizes them to 100%. Other numeric columns can become signals; ask whether higher is good or bad.
2. **Reference date:** the day the data was exported (default: today).
3. **Thresholds:** red at risk ≥ 0.75; yellow between 0 and 0.75; "act this week" = red and renews within 75 days. Only change them if the user wants to.

## Step 4 · Run

1. Write `subz_config.json` in the user's folder. Full template in `examples/config_example.json` and a sample final answer in `examples/example_response.md` (the first entry in `sources` is the portfolio; `columns` maps file column → script name; `fill_missing` says what an account with no record in that source gets, `0` or `"median"`).
2. Run `python SCRIPT run --config subz_config.json --output results/` (in Claude.ai, use the conversation's output folder instead of `results/`).
3. Read the `warnings` and tell the user about each in one line (duplicates removed, accounts with no record, accounts outside the portfolio). If most accounts had no record in a source or a signal came out flat, stop and fix it before analyzing.

## Step 5 · Analyze and propose actions

Read `results/summary.json` (and `results/prioritized_portfolio.csv` if you need more context). Answer in this format:

1. **Overview** (2 to 3 lines): accounts by status, MRR at risk over total MRR, how many accounts to act on this week and how much MRR they add up to.
2. **Act this week**, in the summary's order (highest risk first). For each account:
   - **Company** · MRR · renews in X days · health score
   - *Diagnosis* in one sentence, with numbers: the 1 or 2 signals with the highest `z`, comparing the account's `value` with `portfolio_avg` (e.g. "4 urgent tickets vs. 0.6 on average across the portfolio"). `usage_change` is a fraction: `-0.81` = usage dropped 81%.
   - *Action*: one concrete action for this week taken from `references/playbook.md`, adapted to the account: what to do, with whom and by when.
3. **Red with a later renewal:** one line per account with the recovery plan.
4. **Yellow (watch):** name and main driver.
5. Offer to: save the plan to `results/action_plan.md`, run it again with other weights (showing who entered and who left red) or open the full spreadsheet.

## Rules

- Every number in the answer comes from `summary.json` or the generated spreadsheet. Never make up or round numbers up.
- The health score is a priority thermometer **relative to the portfolio**, not a churn prediction. If the whole portfolio is in bad shape, the z-score won't show it, because it compares accounts with each other. Say so if the user treats the score as a prediction.
- With fewer than 10 accounts the z-score swings a lot: warn the user and treat it as a hint.
- Don't send customer data to other services or put it in web searches.
- Don't change the user's original files; everything generated goes to `results/`.
