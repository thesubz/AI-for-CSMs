"""Subz: health score da carteira por z-score (mesma conta do notebook health_score_passo_a_passo.ipynb).

Uso:
  python health_score.py inspecionar crm.xlsx tickets.csv      # mostra colunas, tipos e exemplos
  python health_score.py rodar --config subz_config.json --saida resultado/

Caminhos dentro do config podem ser relativos à pasta onde o comando é rodado ou à pasta do próprio config.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

PADRAO = {
    "limiar_amarelo": 0.0,
    "limiar_vermelho": 0.75,
    "janela_renovacao_dias": 75,
}
COLUNAS_DATA = {"data_renovacao"}
COLUNAS_TEXTO = {"account_id", "empresa", "plano", "segmento", "csm"}


# ---------- leitura e limpeza ----------

def ler(caminho: str, aba=None) -> pd.DataFrame:
    p = Path(caminho)
    if p.suffix.lower() in {".xlsx", ".xlsm", ".xls"}:
        return pd.read_excel(p, sheet_name=aba if aba is not None else 0)
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(p, sep=None, engine="python", encoding=enc)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"não consegui ler {p}")


def para_numero(s: pd.Series) -> pd.Series:
    """Aceita número, 'R$ 4.200,00', '4,5', '12%'."""
    if pd.api.types.is_numeric_dtype(s):
        return s.astype(float)
    t = s.astype(str).str.strip().str.replace(r"[R$\s%]", "", regex=True)
    br = t.str.contains(",", regex=False)
    t = t.where(~br, t.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(t, errors="coerce")


def para_data(s: pd.Series) -> pd.Series:
    """Aceita data do Excel, '2027-01-15' e '15/01/2027'. ISO primeiro: com dayfirst, '2027-01-10' viraria 1º de outubro."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return s
    t = s.astype(str).str.strip()
    iso = pd.to_datetime(t, format="ISO8601", errors="coerce")
    br = pd.to_datetime(t, format="%d/%m/%Y", errors="coerce")
    resto = pd.to_datetime(t, dayfirst=True, format="mixed", errors="coerce")
    return iso.fillna(br).fillna(resto)


def para_id(s: pd.Series) -> pd.Series:
    if pd.api.types.is_float_dtype(s):
        s = s.astype("Int64")
    return s.astype(str).str.strip().str.upper()


def carregar_base(cfg: dict, avisos: list) -> pd.DataFrame:
    df = ler(cfg["arquivo"], cfg.get("aba"))
    df.columns = [str(c).strip() for c in df.columns]
    mapa = {cfg["id"]: "account_id", **cfg.get("colunas", {})}
    faltando = [c for c in mapa if c not in df.columns]
    if faltando:
        raise SystemExit(f"[{cfg['arquivo']}] colunas não encontradas: {faltando}. Disponíveis: {list(df.columns)}")
    df = df[list(mapa)].rename(columns=mapa)
    df["account_id"] = para_id(df["account_id"])
    for col in df.columns:
        if col in COLUNAS_DATA:
            df[col] = para_data(df[col])
        elif col in COLUNAS_TEXTO:
            df[col] = df[col].astype(str).str.strip()
        else:
            antes = df[col].notna().sum()
            df[col] = para_numero(df[col])
            perdidos = antes - df[col].notna().sum()
            if perdidos:
                avisos.append(f"{cfg['arquivo']}: {perdidos} valor(es) de '{col}' não viraram número")
    dup = int(df.duplicated("account_id").sum())
    if dup:
        avisos.append(f"{cfg['arquivo']}: {dup} conta(s) duplicada(s) removida(s)")
        df = df.drop_duplicates("account_id")
    return df


# ---------- score ----------

def rodar(config: dict, saida: Path) -> dict:
    avisos: list[str] = []
    cfg = {**PADRAO, **config}
    hoje = pd.Timestamp(cfg["data_referencia"]) if cfg.get("data_referencia") else pd.Timestamp.today().normalize()

    bases = cfg["bases"]
    df = carregar_base(bases[0], avisos)
    for b in bases[1:]:
        outra = carregar_base(b, avisos)
        so_la = sorted(set(outra["account_id"]) - set(df["account_id"]))
        if so_la:
            avisos.append(f"{b['arquivo']}: {len(so_la)} conta(s) fora da carteira ignorada(s): {so_la[:10]}")
        df = df.merge(outra, on="account_id", how="left", indicator=True)
        sem = int((df["_merge"] == "left_only").sum())
        df = df.drop(columns="_merge")
        cols = [c for c in outra.columns if c != "account_id"]
        if b.get("preencher_vazio", 0) == "mediana":
            df[cols] = df[cols].fillna(df[cols].median(numeric_only=True))
            regra = "mediana da carteira"
        else:
            num = [c for c in cols if pd.api.types.is_numeric_dtype(df[c])]
            df[num] = df[num].fillna(b.get("preencher_vazio", 0))
            regra = str(b.get("preencher_vazio", 0))
        if sem:
            avisos.append(f"{b['arquivo']}: {sem} conta(s) da carteira sem registro, preenchidas com {regra}")

    if "empresa" not in df:
        df["empresa"] = df["account_id"]
    if {"uso_atual", "uso_anterior"} <= set(df.columns):
        ant = df["uso_anterior"].replace(0, np.nan)
        df["variacao_uso"] = ((df["uso_atual"] - ant) / ant).fillna(0)
    if "data_renovacao" in df:
        df["dias_para_renovar"] = (df["data_renovacao"] - hoje).dt.days

    sinais = cfg["sinais"]
    total = sum(s["peso"] for s in sinais.values())
    if total <= 0:
        raise SystemExit("a soma dos pesos precisa ser maior que zero")
    medias, zcols = {}, []
    risco = 0
    for nome, s in sinais.items():
        col = s["coluna"]
        if col not in df:
            raise SystemExit(f"sinal '{nome}': coluna '{col}' não existe. Disponíveis: {list(df.columns)}")
        vazios = int(df[col].isna().sum())
        if vazios:
            avisos.append(f"sinal '{nome}': {vazios} conta(s) sem valor, preenchidas com a mediana")
            df[col] = df[col].fillna(df[col].median())
        media, desvio = df[col].mean(), df[col].std(ddof=0)
        medias[nome] = media
        if not desvio or np.isnan(desvio):
            avisos.append(f"sinal '{nome}': todas as contas têm o mesmo valor, z = 0")
            z = pd.Series(0.0, index=df.index)
        else:
            z = (df[col] - media) / desvio
        df[f"z_{nome}"] = (-z if s.get("alto_e_bom") else z).round(2)
        zcols.append(f"z_{nome}")
        risco = risco + (s["peso"] / total) * df[f"z_{nome}"]

    df["z_risco"] = risco.round(2)
    df["health_score"] = (100 / (1 + np.exp(1.2 * df["z_risco"]))).round().astype(int)
    df["status"] = pd.cut(df["z_risco"], [-np.inf, cfg["limiar_amarelo"], cfg["limiar_vermelho"], np.inf],
                          labels=["verde", "amarelo", "vermelho"], right=False).astype(str)
    df["principal_motivo"] = df[zcols].idxmax(axis=1).str.removeprefix("z_").str.replace("_", " ")
    df.loc[df["status"] == "verde", "principal_motivo"] = "—"
    if "dias_para_renovar" in df:
        df["agir_esta_semana"] = (df["status"] == "vermelho") & (df["dias_para_renovar"] <= cfg["janela_renovacao_dias"])
    else:
        avisos.append("sem data de renovação: 'agir esta semana' = todas as contas em vermelho")
        df["agir_esta_semana"] = df["status"] == "vermelho"
    df = df.sort_values("z_risco", ascending=False).reset_index(drop=True)

    if len(df) < 10:
        avisos.append(f"só {len(df)} contas: com poucas contas o z-score oscila muito, use como indicação")

    # ---------- saídas ----------
    def num(v):
        if pd.isna(v):
            return None
        return round(float(v), 3) if isinstance(v, (float, np.floating)) else int(v) if isinstance(v, (int, np.integer)) else v

    def detalhe(r) -> dict:
        d = {k: num(r[k]) for k in ["account_id", "empresa", "plano", "mrr", "dias_para_renovar",
                                    "health_score", "z_risco", "principal_motivo"] if k in r}
        d["sinais"] = {n: {"valor": num(r[s["coluna"]]), "media_carteira": num(medias[n]), "z": num(r[f"z_{n}"])}
                       for n, s in sinais.items()}
        return d

    vermelho = df[df["status"] == "vermelho"]
    resumo = {
        "data_referencia": str(hoje.date()),
        "contas": int(len(df)),
        "contas_por_status": {"vermelho": int(len(vermelho)),
                              "amarelo": int((df["status"] == "amarelo").sum()),
                              "verde": int((df["status"] == "verde").sum())},
        "pesos_usados_pct": {n: round(100 * s["peso"] / total, 1) for n, s in sinais.items()},
        "limiares": {"amarelo": cfg["limiar_amarelo"], "vermelho": cfg["limiar_vermelho"],
                     "janela_renovacao_dias": cfg["janela_renovacao_dias"]},
        "avisos": avisos,
    }
    if "mrr" in df:
        agir = df[df["agir_esta_semana"]]
        resumo |= {"mrr_total": num(df["mrr"].sum()), "mrr_em_risco": num(vermelho["mrr"].sum()),
                   "mrr_agir_esta_semana": num(agir["mrr"].sum())}
    resumo["agir_esta_semana"] = [detalhe(r) for _, r in df[df["agir_esta_semana"]].iterrows()]
    resumo["vermelho_fora_da_janela"] = [detalhe(r) for _, r in vermelho[~vermelho["agir_esta_semana"]].iterrows()]
    resumo["em_atencao_amarelo"] = [
        {k: num(r[k]) for k in ["empresa", "mrr", "dias_para_renovar", "health_score", "z_risco", "principal_motivo"] if k in r}
        for _, r in df[df["status"] == "amarelo"].iterrows()
    ]

    saida.mkdir(parents=True, exist_ok=True)
    primeiras = [c for c in ["account_id", "empresa", "plano", "mrr", "dias_para_renovar", "health_score", "z_risco",
                             "status", "principal_motivo", "agir_esta_semana"] if c in df]
    df = df[primeiras + zcols + [c for c in df.columns if c not in primeiras + zcols]]
    df.to_csv(saida / "carteira_priorizada.csv", index=False)
    try:
        df.to_excel(saida / "carteira_priorizada.xlsx", index=False)
    except ImportError:
        avisos.append("openpyxl não instalado: só o CSV foi gerado (pip install openpyxl)")
    (saida / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2), encoding="utf-8")
    return resumo


# ---------- inspeção ----------

def inspecionar(arquivos: list[str]) -> None:
    for arq in arquivos:
        p = Path(arq)
        abas = [None]
        if p.suffix.lower() in {".xlsx", ".xlsm", ".xls"}:
            abas = pd.ExcelFile(p).sheet_names
        for aba in abas:
            df = ler(arq, aba)
            titulo = f"{arq}" + (f" [aba: {aba}]" if aba else "")
            print(f"\n=== {titulo}: {len(df)} linhas x {df.shape[1]} colunas")
            for c in df.columns:
                s = df[c]
                ex = ", ".join(repr(v) if isinstance(v, str) else str(v) for v in s.dropna().unique()[:3])
                unico = " (único por linha)" if s.nunique() == len(s) else ""
                print(f"  - {c!r}: {s.dtype}, {s.isna().sum()} vazio(s){unico} | ex.: {ex}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Subz: health score da carteira por z-score")
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("inspecionar", help="mostra colunas, tipos e exemplos de cada arquivo")
    i.add_argument("arquivos", nargs="+")
    r = sub.add_parser("rodar", help="calcula o health score a partir de um config JSON")
    r.add_argument("--config", required=True)
    r.add_argument("--saida", default="resultado")
    a = ap.parse_args()

    if a.cmd == "inspecionar":
        inspecionar(a.arquivos)
        return
    pasta_config = Path(a.config).parent
    config = json.loads(Path(a.config).read_text(encoding="utf-8"))
    for b in config["bases"]:
        p = Path(b["arquivo"])
        if not p.exists() and (pasta_config / p).exists():
            p = pasta_config / p
        if not p.exists():
            raise SystemExit(f"arquivo não encontrado: {b['arquivo']}")
        b["arquivo"] = str(p)
    resumo = rodar(config, Path(a.saida))
    curto = {k: v for k, v in resumo.items() if k not in {"agir_esta_semana", "vermelho_fora_da_janela", "em_atencao_amarelo"}}
    curto["agir_esta_semana"] = [c["empresa"] for c in resumo["agir_esta_semana"]]
    print(json.dumps(curto, ensure_ascii=False, indent=2))
    print(f"\nArquivos em {a.saida}/: carteira_priorizada.csv, carteira_priorizada.xlsx, resumo.json")


if __name__ == "__main__":
    main()
