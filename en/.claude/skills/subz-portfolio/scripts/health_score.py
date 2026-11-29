"""Subz: portfolio health score with z-scores (same math as the health_score_step_by_step.ipynb notebook).

Usage:
  python health_score.py inspect crm.xlsx tickets.csv      # shows columns, types and sample values
  python health_score.py run --config subz_config.json --output results/

Paths inside the config can be relative to the folder the command is run from or to the config's own folder.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

DEFAULTS = {
    "yellow_threshold": 0.0,
    "red_threshold": 0.75,
    "renewal_window_days": 75,
}
DATE_COLUMNS = {"renewal_date"}
TEXT_COLUMNS = {"account_id", "company", "plan", "segment", "csm"}


# ---------- reading and cleaning ----------

def read(path: str, sheet=None) -> pd.DataFrame:
    p = Path(path)
    if p.suffix.lower() in {".xlsx", ".xlsm", ".xls"}:
        return pd.read_excel(p, sheet_name=sheet if sheet is not None else 0)
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(p, sep=None, engine="python", encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"could not read {p}")


def _clean_number(x) -> str:
    if not isinstance(x, str) or x in ("", "-"):
        return ""
    if "," in x and "." in x:  # the separator that comes last is the decimal one
        return x.replace(".", "").replace(",", ".") if x.rfind(",") > x.rfind(".") else x.replace(",", "")
    if "," in x:  # 4,200 (thousands) vs 4,5 (decimal)
        return x.replace(",", "") if re.fullmatch(r"-?\d{1,3}(,\d{3})+", x) else x.replace(",", ".")
    return x


def to_number(s: pd.Series) -> pd.Series:
    """Accepts numbers, '$4,200.00', '4.200,00', '€ 1.234,5', '12%'."""
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    t = s.astype(str).str.strip().str.replace(r"[^\d,.\-]", "", regex=True)
    return pd.to_numeric(t.map(_clean_number), errors="coerce")


def to_date(s: pd.Series, date_format: str | None = None) -> pd.Series:
    """Accepts Excel dates, '2027-01-15' and '01/15/2027' (US). Set date_format in the config for '15/01/2027'."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    t = s.astype(str).str.strip()
    if date_format:
        return pd.to_datetime(t, format=date_format, errors="coerce")
    iso = pd.to_datetime(t, format="ISO8601", errors="coerce")
    us = pd.to_datetime(t, format="%m/%d/%Y", errors="coerce")
    rest = pd.to_datetime(t, format="mixed", errors="coerce")
    return iso.fillna(us).fillna(rest)


def to_id(s: pd.Series) -> pd.Series:
    if pd.api.types.is_float_dtype(s):
        s = s.astype("Int64")
    return s.astype(str).str.strip().str.upper()


def load_source(cfg: dict, date_format: str | None, warnings: list) -> pd.DataFrame:
    df = read(cfg["file"], cfg.get("sheet"))
    df.columns = [str(c).strip() for c in df.columns]
    mapping = {cfg["id"]: "account_id", **cfg.get("columns", {})}
    missing = [c for c in mapping if c not in df.columns]
    if missing:
        raise SystemExit(f"[{cfg['file']}] columns not found: {missing}. Available: {list(df.columns)}")
    df = df[list(mapping)].rename(columns=mapping)
    df["account_id"] = to_id(df["account_id"])
    for col in df.columns:
        if col in DATE_COLUMNS:
            df[col] = to_date(df[col], date_format)
            bad = int(df[col].isna().sum())
            if bad:
                warnings.append(f"{cfg['file']}: {bad} value(s) of '{col}' could not be read as a date")
        elif col in TEXT_COLUMNS:
            df[col] = df[col].astype(str).str.strip()
        else:
            before = df[col].notna().sum()
            df[col] = to_number(df[col])
            lost = before - df[col].notna().sum()
            if lost:
                warnings.append(f"{cfg['file']}: {lost} value(s) of '{col}' could not be read as a number")
    dup = int(df.duplicated("account_id").sum())
    if dup:
        warnings.append(f"{cfg['file']}: {dup} duplicate account(s) removed")
        df = df.drop_duplicates("account_id")
    return df


# ---------- score ----------

def run(config: dict, output: Path) -> dict:
    warnings: list[str] = []
    cfg = {**DEFAULTS, **config}
    today = pd.Timestamp(cfg["reference_date"]) if cfg.get("reference_date") else pd.Timestamp.today().normalize()
    date_format = cfg.get("date_format")

    sources = cfg["sources"]
    df = load_source(sources[0], date_format, warnings)
    for src in sources[1:]:
        other = load_source(src, date_format, warnings)
        only_there = sorted(set(other["account_id"]) - set(df["account_id"]))
        if only_there:
            warnings.append(f"{src['file']}: {len(only_there)} account(s) outside the portfolio ignored: {only_there[:10]}")
        df = df.merge(other, on="account_id", how="left", indicator=True)
        no_record = int((df["_merge"] == "left_only").sum())
        df = df.drop(columns="_merge")
        cols = [c for c in other.columns if c != "account_id"]
        if src.get("fill_missing", 0) == "median":
            df[cols] = df[cols].fillna(df[cols].median(numeric_only=True))
            rule = "the portfolio median"
        else:
            num = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
            df[num] = df[num].fillna(src.get("fill_missing", 0))
            rule = str(src.get("fill_missing", 0))
        if no_record:
            warnings.append(f"{src['file']}: {no_record} portfolio account(s) with no record, filled with {rule}")

    if "company" not in df:
        df["company"] = df["account_id"]
    if {"usage_current", "usage_previous"} <= set(df.columns):
        prev = df["usage_previous"].replace(0, np.nan)
        df["usage_change"] = ((df["usage_current"] - prev) / prev).fillna(0)
    if "renewal_date" in df:
        df["days_to_renewal"] = (df["renewal_date"] - today).dt.days

    signals = cfg["signals"]
    total = sum(s["weight"] for s in signals.values())
    if total <= 0:
        raise SystemExit("the weights must add up to more than zero")
    averages, zcols = {}, []
    risk = 0
    for name, s in signals.items():
        col = s["column"]
        if col not in df:
            raise SystemExit(f"signal '{name}': column '{col}' does not exist. Available: {list(df.columns)}")
        empty = int(df[col].isna().sum())
        if empty:
            warnings.append(f"signal '{name}': {empty} account(s) with no value, filled with the median")
            df[col] = df[col].fillna(df[col].median())
        avg, std = df[col].mean(), df[col].std(ddof=0)
        averages[name] = avg
        if not std or np.isnan(std):
            warnings.append(f"signal '{name}': every account has the same value, z = 0")
            z = pd.Series(0.0, index=df.index)
        else:
            z = (df[col] - avg) / std
        df[f"z_{name}"] = (-z if s.get("higher_is_better") else z).round(2)
        zcols.append(f"z_{name}")
        risk = risk + (s["weight"] / total) * df[f"z_{name}"]

    df["z_risk"] = risk.round(2)
    df["health_score"] = (100 / (1 + np.exp(1.2 * df["z_risk"]))).round().astype(int)
    df["status"] = pd.cut(df["z_risk"], [-np.inf, cfg["yellow_threshold"], cfg["red_threshold"], np.inf],
                          labels=["green", "yellow", "red"], right=False).astype(str)
    df["main_driver"] = df[zcols].idxmax(axis=1).str.removeprefix("z_").str.replace("_", " ")
    df.loc[df["status"] == "green", "main_driver"] = "—"
    if "days_to_renewal" in df:
        df["act_this_week"] = (df["status"] == "red") & (df["days_to_renewal"] <= cfg["renewal_window_days"])
    else:
        warnings.append("no renewal date: 'act this week' = every red account")
        df["act_this_week"] = df["status"] == "red"
    df = df.sort_values("z_risk", ascending=False).reset_index(drop=True)

    if len(df) < 10:
        warnings.append(f"only {len(df)} accounts: with few accounts the z-score swings a lot, treat it as a hint")

    # ---------- outputs ----------
    def num(v):
        if pd.isna(v):
            return None
        return round(float(v), 3) if isinstance(v, (float, np.floating)) else int(v) if isinstance(v, (int, np.integer)) else v

    def detail(r) -> dict:
        d = {k: num(r[k]) for k in ["account_id", "company", "plan", "mrr", "days_to_renewal",
                                    "health_score", "z_risk", "main_driver"] if k in r}
        d["signals"] = {n: {"value": num(r[s["column"]]), "portfolio_avg": num(averages[n]), "z": num(r[f"z_{n}"])}
                        for n, s in signals.items()}
        return d

    red = df[df["status"] == "red"]
    summary = {
        "reference_date": str(today.date()),
        "accounts": int(len(df)),
        "accounts_by_status": {"red": int(len(red)),
                               "yellow": int((df["status"] == "yellow").sum()),
                               "green": int((df["status"] == "green").sum())},
        "weights_used_pct": {n: round(100 * s["weight"] / total, 1) for n, s in signals.items()},
        "thresholds": {"yellow": cfg["yellow_threshold"], "red": cfg["red_threshold"],
                       "renewal_window_days": cfg["renewal_window_days"]},
        "warnings": warnings,
    }
    if "mrr" in df:
        act = df[df["act_this_week"]]
        summary |= {"mrr_total": num(df["mrr"].sum()), "mrr_at_risk": num(red["mrr"].sum()),
                    "mrr_act_this_week": num(act["mrr"].sum())}
    summary["act_this_week"] = [detail(r) for _, r in df[df["act_this_week"]].iterrows()]
    summary["red_outside_window"] = [detail(r) for _, r in red[~red["act_this_week"]].iterrows()]
    summary["yellow_watchlist"] = [
        {k: num(r[k]) for k in ["company", "mrr", "days_to_renewal", "health_score", "z_risk", "main_driver"] if k in r}
        for _, r in df[df["status"] == "yellow"].iterrows()
    ]

    output.mkdir(parents=True, exist_ok=True)
    first = [c for c in ["account_id", "company", "plan", "mrr", "days_to_renewal", "health_score", "z_risk",
                         "status", "main_driver", "act_this_week"] if c in df]
    df = df[first + zcols + [c for c in df.columns if c not in first + zcols]]
    df.to_csv(output / "prioritized_portfolio.csv", index=False)
    try:
        df.to_excel(output / "prioritized_portfolio.xlsx", index=False)
    except ImportError:
        warnings.append("openpyxl not installed: only the CSV was written (pip install openpyxl)")
    (output / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


# ---------- inspection ----------

def inspect(files: list[str]) -> None:
    for f in files:
        p = Path(f)
        sheets = [None]
        if p.suffix.lower() in {".xlsx", ".xlsm", ".xls"}:
            sheets = pd.ExcelFile(p).sheet_names
        for sheet in sheets:
            df = read(f, sheet)
            title = f"{f}" + (f" [sheet: {sheet}]" if sheet else "")
            print(f"\n=== {title}: {len(df)} rows x {df.shape[1]} columns")
            for c in df.columns:
                s = df[c]
                ex = ", ".join(repr(v) if isinstance(v, str) else str(v) for v in s.dropna().unique()[:3])
                unique = " (unique per row)" if s.nunique() == len(s) else ""
                print(f"  - {c!r}: {s.dtype}, {s.isna().sum()} empty{unique} | e.g.: {ex}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Subz: portfolio health score with z-scores")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inspect", help="shows the columns, types and sample values of each file")
    i.add_argument("files", nargs="+")
    r = sub.add_parser("run", help="computes the health score from a JSON config")
    r.add_argument("--config", required=True)
    r.add_argument("--output", default="results")
    a = ap.parse_args()

    if a.cmd == "inspect":
        inspect(a.files)
        return
    config_dir = Path(a.config).parent
    config = json.loads(Path(a.config).read_text(encoding="utf-8"))
    for src in config["sources"]:
        p = Path(src["file"])
        if not p.exists() and (config_dir / p).exists():
            p = config_dir / p
        if not p.exists():
            raise SystemExit(f"file not found: {src['file']}")
        src["file"] = str(p)
    summary = run(config, Path(a.output))
    short = {k: v for k, v in summary.items() if k not in {"act_this_week", "red_outside_window", "yellow_watchlist"}}
    short["act_this_week"] = [c["company"] for c in summary["act_this_week"]]
    print(json.dumps(short, ensure_ascii=False, indent=2))
    print(f"\nFiles in {a.output}/: prioritized_portfolio.csv, prioritized_portfolio.xlsx, summary.json")


if __name__ == "__main__":
    main()
