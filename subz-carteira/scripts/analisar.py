"""Passo 2 da skill: health score e z-score do health score.

Uso: python analisar.py crm.csv tickets.csv [--saida resultado] [--hoje AAAA-MM-DD]
Saída: resultado/health_score.csv, resultado/resumo.json, resultado/verificacao.json
"""
import argparse
import json
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
import subz  # noqa: E402

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Subz: health score + z-score da carteira")
    ap.add_argument("crm"); ap.add_argument("tickets")
    ap.add_argument("--saida", default="resultado")
    ap.add_argument("--hoje", help="data de referência AAAA-MM-DD (padrão: hoje)")
    a = ap.parse_args()
    base, rel = subz.preparar(a.crm, a.tickets)
    df, resumo = subz.health_e_z(base, pd.Timestamp(a.hoje) if a.hoje else None)
    subz.salvar(df, resumo, rel, Path(a.saida))
    print(json.dumps({k: v for k, v in resumo.items() if k != "top_risco"}, ensure_ascii=False, indent=2, default=str))
