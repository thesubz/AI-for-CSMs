"""Núcleo da skill subz-carteira: lê as bases, acha as colunas, cruza pelo cliente,
calcula o health score e o z-score do health score.

Funciona com CSV ou Excel, com tickets já somados por cliente ou um ticket por linha.
"""
from __future__ import annotations

import difflib
import json
import re
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------- colunas
SINONIMOS = {
    "id": ["account_id", "id_conta", "id_cliente", "customer_id", "company_id", "conta_id", "id"],
    "cliente": ["cliente", "empresa", "conta", "nome_cliente", "nome_da_empresa", "account", "account_name",
                "company", "company_name", "customer", "customer_name", "organizacao", "organization", "razao_social", "nome"],
    "mrr": ["mrr", "receita_mensal", "valor_mensal", "mensalidade", "monthly_revenue", "mrr_atual"],
    "arr": ["arr", "receita_anual", "valor_anual", "acv", "annual_revenue", "contract_value"],
    "renovacao": ["data_renovacao", "renovacao", "renewal", "renewal_date", "data_de_renovacao", "fim_contrato",
                  "contract_end", "contract_end_date", "vencimento", "end_date"],
    "uso_atual": ["logins_30d", "uso_atual", "usage", "usage_30d", "logins", "usuarios_ativos", "active_users",
                  "sessoes_30d", "eventos_30d"],
    "uso_anterior": ["logins_30d_ant", "logins_30d_anteriores", "logins_30d_anterior", "uso_anterior", "usage_prev", "usage_previous", "logins_anterior",
                     "usuarios_ativos_ant", "active_users_prev", "sessoes_30d_ant"],
    "features": ["features_ativas", "features", "adocao", "adoption", "modulos_ativos", "features_used"],
    # tickets já somados por cliente
    "tickets_abertos": ["tickets_abertos", "open_tickets", "abertos", "chamados_abertos"],
    "tickets_urgentes": ["tickets_alta_prioridade", "tickets_urgentes", "urgent_tickets", "high_priority_tickets",
                         "chamados_urgentes"],
    "tempo_resolucao": ["tempo_medio_resolucao_h", "tempo_resolucao", "avg_resolution_hours", "resolution_time",
                        "tempo_medio_resolucao"],
    # tickets um por linha
    "status": ["status", "situacao", "estado", "state"],
    "prioridade": ["prioridade", "priority", "urgencia", "severity", "severidade"],
    "criado_em": ["criado_em", "data_abertura", "aberto_em", "created_at", "created", "data_criacao", "opened_at"],
    "resolvido_em": ["resolvido_em", "data_resolucao", "fechado_em", "resolved_at", "closed_at", "solved_at", "data_fechamento"],
}
ABERTO = ["abert", "open", "pend", "novo", "new", "em andamento", "andamento", "progress", "aguard", "hold"]
URGENTE = ["alta", "high", "urgent", "critic", "p1", "p0", "1"]

# sinal -> (peso, sentido)   sentido 1 = quanto maior melhor
SINAIS = {
    "variacao_uso": (0.30, 1),
    "features": (0.20, 1),
    "tickets_urgentes": (0.20, -1),
    "tickets_abertos": (0.15, -1),
    "tempo_resolucao": (0.15, -1),
}
NOMES_SINAIS = {"variacao_uso": "queda de uso", "features": "baixa adoção", "tickets_urgentes": "tickets urgentes",
                "tickets_abertos": "tickets abertos", "tempo_resolucao": "suporte lento"}
Z_RISCO, Z_ATENCAO = -1.0, -0.5        # z do health score
DIAS_RENOVACAO = 75
SUFIXOS = {"ltda", "sa", "s", "a", "me", "epp", "eireli", "inc", "llc", "ltd", "corp", "co", "group", "grupo", "do", "da", "de", "brasil"}


def _slug(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def normalizar_nome(s) -> str:
    toks = [t for t in _slug(s).split("_") if t and t not in SUFIXOS]
    return " ".join(toks)


def ler(caminho: str | Path) -> pd.DataFrame:
    p = Path(caminho)
    if p.suffix.lower() in (".xlsx", ".xls"):
        df = pd.read_excel(p)
    else:
        df = pd.read_csv(p, sep=None, engine="python", encoding_errors="replace")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def achar_colunas(df: pd.DataFrame) -> dict:
    """Papel -> nome da coluna, pelos sinônimos (comparação sem acento e sem caixa)."""
    slugs = {_slug(c): c for c in df.columns}
    achadas = {}
    for papel, sins in SINONIMOS.items():
        for s in sins:
            if s in slugs and slugs[s] not in achadas.values():
                achadas[papel] = slugs[s]
                break
    return achadas


def datas(serie: pd.Series) -> pd.Series:
    """Aceita AAAA-MM-DD (com ou sem hora) e DD/MM/AAAA."""
    a = pd.to_datetime(serie, errors="coerce", format="ISO8601")
    if a.notna().mean() < 0.8:
        b = pd.to_datetime(serie, errors="coerce", dayfirst=True)
        if b.notna().mean() > a.notna().mean():
            a = b
    return a


def eh_um_ticket_por_linha(df: pd.DataFrame, chave: str) -> bool:
    return df[chave].duplicated().any()


def agregar_tickets(df: pd.DataFrame, chave: str, col: dict) -> pd.DataFrame:
    """Um ticket por linha -> uma linha por cliente com abertos, urgentes e tempo médio de resolução (h)."""
    g = pd.DataFrame({"_chave": df[chave]})
    if "status" in col:
        st = df[col["status"]].astype(str).str.lower()
        g["tickets_abertos"] = st.apply(lambda v: any(k in v for k in ABERTO)).astype(int)
    if "prioridade" in col:
        pr = df[col["prioridade"]].astype(str).str.lower().str.strip()
        g["tickets_urgentes"] = pr.apply(lambda v: any(v.startswith(k) for k in URGENTE)).astype(int)
    if "criado_em" in col and "resolvido_em" in col:
        a, b = datas(df[col["criado_em"]]), datas(df[col["resolvido_em"]])
        g["tempo_resolucao"] = (b - a).dt.total_seconds() / 3600
    agg = {k: ("sum" if k != "tempo_resolucao" else "mean") for k in g.columns if k != "_chave"}
    out = g.groupby("_chave", as_index=False).agg(agg)
    out["tickets_total"] = g.groupby("_chave").size().values
    return out.rename(columns={"_chave": chave})


def cruzar(crm: pd.DataFrame, tix: pd.DataFrame, k_crm: str, k_tix: str, por_nome: bool):
    """Junta as bases. Por nome: normaliza e, se não bater, tenta um nome parecido (>= 0,88)."""
    rel = {"exatos": 0, "aproximados": [], "sem_ticket": [], "so_nos_tickets": []}
    if por_nome:
        crm = crm.assign(_k=crm[k_crm].map(normalizar_nome))
        tix = tix.assign(_k=tix[k_tix].map(normalizar_nome))
        chaves_tix = list(tix["_k"].unique())
        mapa = {}
        for k in crm["_k"].unique():
            if k in chaves_tix:
                mapa[k] = k
            else:
                m = difflib.get_close_matches(k, chaves_tix, n=1, cutoff=0.88)
                if m:
                    mapa[k] = m[0]
        usados = set(mapa.values())
        for _, r in crm.iterrows():
            k = r["_k"]
            if k in mapa and mapa[k] == k:
                rel["exatos"] += 1
            elif k in mapa:
                orig = tix.loc[tix["_k"] == mapa[k], k_tix].iloc[0]
                rel["aproximados"].append(f"{r[k_crm]} ≈ {orig}")
            else:
                rel["sem_ticket"].append(str(r[k_crm]))
        rel["so_nos_tickets"] = tix.loc[~tix["_k"].isin(usados), k_tix].astype(str).tolist()
        crm["_k"] = crm["_k"].map(lambda k: mapa.get(k, k))
        juntos = crm.merge(tix.drop(columns=[k_tix]), on="_k", how="left").drop(columns=["_k"])
    else:
        ids = set(tix[k_tix])
        rel["exatos"] = int(crm[k_crm].isin(ids).sum())
        rel["sem_ticket"] = crm.loc[~crm[k_crm].isin(ids), k_crm].astype(str).tolist()
        rel["so_nos_tickets"] = tix.loc[~tix[k_tix].isin(set(crm[k_crm])), k_tix].astype(str).tolist()
        t2 = tix.rename(columns={k_tix: k_crm}) if k_tix != k_crm else tix
        juntos = crm.merge(t2, on=k_crm, how="left", suffixes=("", "_tix"))
    return juntos, rel


def preparar(crm_p, tix_p) -> tuple[pd.DataFrame, dict]:
    """Lê, acha colunas, agrega tickets se preciso e cruza. Devolve a base única + relatório."""
    crm, tix = ler(crm_p), ler(tix_p)
    c_crm, c_tix = achar_colunas(crm), achar_colunas(tix)
    rel = {"colunas_crm": c_crm, "colunas_tickets": c_tix, "avisos": []}
    # chave: id em comum, senão nome do cliente
    if "id" in c_crm and "id" in c_tix and crm[c_crm["id"]].isin(set(tix[c_tix["id"]])).mean() > 0.5:
        k_crm, k_tix, por_nome = c_crm["id"], c_tix["id"], False
    elif "cliente" in c_crm and "cliente" in c_tix:
        k_crm, k_tix, por_nome = c_crm["cliente"], c_tix["cliente"], True
    else:
        raise SystemExit("Não achei uma coluna de cliente em comum nas duas bases. "
                         "As duas precisam ter o nome (ou o ID) do cliente.")
    rel["chave"] = {"crm": k_crm, "tickets": k_tix, "tipo": "nome do cliente" if por_nome else "ID"}
    if eh_um_ticket_por_linha(tix, k_tix):
        rel["tickets_formato"] = "um ticket por linha (somei por cliente)"
        tix = agregar_tickets(tix, k_tix, c_tix)
    else:
        rel["tickets_formato"] = "já somado por cliente"
        tix = tix.rename(columns={c_tix[p]: p for p in ("tickets_abertos", "tickets_urgentes", "tempo_resolucao") if p in c_tix})
    base, cr = cruzar(crm, tix, k_crm, k_tix, por_nome)
    rel["cruzamento"] = cr
    # colunas padrão
    out = pd.DataFrame({"cliente": base[c_crm.get("cliente", k_crm)].astype(str)})
    if "mrr" in c_crm:
        out["mrr"] = pd.to_numeric(base[c_crm["mrr"]], errors="coerce")
    elif "arr" in c_crm:
        out["mrr"] = pd.to_numeric(base[c_crm["arr"]], errors="coerce") / 12
        rel["avisos"].append("Usei ARR ÷ 12 como MRR.")
    if "renovacao" in c_crm:
        out["data_renovacao"] = datas(base[c_crm["renovacao"]])
    if "uso_atual" in c_crm and "uso_anterior" in c_crm:
        a = pd.to_numeric(base[c_crm["uso_atual"]], errors="coerce")
        b = pd.to_numeric(base[c_crm["uso_anterior"]], errors="coerce").replace(0, np.nan)
        out["variacao_uso"] = (a - b) / b
    if "features" in c_crm:
        out["features"] = pd.to_numeric(base[c_crm["features"]], errors="coerce")
    for s in ("tickets_abertos", "tickets_urgentes"):
        if s in base:
            out[s] = pd.to_numeric(base[s], errors="coerce").fillna(0)      # sem ticket = zero ticket
    if "tempo_resolucao" in base:
        t = pd.to_numeric(base["tempo_resolucao"], errors="coerce")
        out["tempo_resolucao"] = t.fillna(t.median())
    faltam = [NOMES_SINAIS[s] for s in SINAIS if s not in out]
    if faltam:
        rel["avisos"].append("Sinais que não achei (a análise roda sem eles): " + ", ".join(faltam) + ".")
    rel["sinais_usados"] = [s for s in SINAIS if s in out]
    return out, rel


def health_e_z(df: pd.DataFrame, hoje: pd.Timestamp | None = None) -> tuple[pd.DataFrame, dict]:
    """1) cada sinal vira nota 0-100 comparando com a carteira (percentil);
       2) health score = média ponderada das notas;
       3) z = (health da conta - média da carteira) / desvio-padrão da carteira."""
    hoje = hoje or pd.Timestamp.today().normalize()
    usados = [s for s in SINAIS if s in df]
    peso_total = sum(SINAIS[s][0] for s in usados)
    hs = 0
    for s in usados:
        peso, sentido = SINAIS[s]
        nota = (df[s] * sentido).rank(pct=True, method="average") * 100
        df[f"nota_{s}"] = nota.round(0)
        hs = hs + nota * peso / peso_total
    df["health_score"] = hs.round(0).astype(int)
    media, desvio = df["health_score"].mean(), df["health_score"].std(ddof=0)
    df["z_health"] = ((df["health_score"] - media) / desvio).round(2)
    df["status"] = np.where(df["z_health"] <= Z_RISCO, "vermelho", np.where(df["z_health"] <= Z_ATENCAO, "amarelo", "verde"))
    notas = [f"nota_{s}" for s in usados]
    df["principal_motivo"] = df[notas].idxmin(axis=1).str.replace("nota_", "").map(NOMES_SINAIS)
    df.loc[df["status"] == "verde", "principal_motivo"] = "—"
    if "data_renovacao" in df:
        df["dias_para_renovar"] = (df["data_renovacao"] - hoje).dt.days
        df["agir_esta_semana"] = (df["status"] == "vermelho") & (df["dias_para_renovar"].between(0, DIAS_RENOVACAO))
    else:
        df["agir_esta_semana"] = df["status"] == "vermelho"
    df = df.sort_values("z_health").reset_index(drop=True)
    resumo = {
        "metodo": "health score (notas por percentil, média ponderada) e depois z-score do health score",
        "contas": int(len(df)),
        "media_health": round(float(media), 1),
        "desvio_health": round(float(desvio), 1),
        "limite_vermelho": f"z <= {Z_RISCO}  (health <= {media + Z_RISCO * desvio:.0f})",
        "vermelho": int((df.status == "vermelho").sum()),
        "amarelo": int((df.status == "amarelo").sum()),
        "verde": int((df.status == "verde").sum()),
        "pesos": {NOMES_SINAIS[s]: round(SINAIS[s][0] / peso_total, 2) for s in usados},
        "agir_esta_semana": df.loc[df.agir_esta_semana, "cliente"].tolist(),
        "top_risco": df.head(8)[["cliente", "health_score", "z_health", "principal_motivo"] +
                                (["dias_para_renovar"] if "dias_para_renovar" in df else []) +
                                (["mrr"] if "mrr" in df else [])].to_dict("records"),
    }
    if "mrr" in df:
        resumo["mrr_total"] = int(df["mrr"].sum())
        resumo["mrr_em_risco"] = int(df.loc[df.status == "vermelho", "mrr"].sum())
    return df, resumo


def salvar(df: pd.DataFrame, resumo: dict, rel: dict, saida: Path):
    saida.mkdir(parents=True, exist_ok=True)
    d = df.copy()
    if "data_renovacao" in d:
        d["data_renovacao"] = d["data_renovacao"].dt.strftime("%Y-%m-%d")
    d.to_csv(saida / "health_score.csv", index=False)
    (saida / "resumo.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=2, default=str))
    (saida / "verificacao.json").write_text(json.dumps(rel, ensure_ascii=False, indent=2, default=str))
