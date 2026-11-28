"""Passo 1 da skill: confere as duas bases antes de analisar.

Uso: python verificar.py crm.csv tickets.csv
Mostra: que colunas encontrou, por qual coluna vai cruzar os clientes,
quantos clientes bateram, quais ficaram de fora e que sinais vão entrar no health score.
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import subz  # noqa: E402

if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit("Uso: python verificar.py crm.csv tickets.csv")
    base, rel = subz.preparar(sys.argv[1], sys.argv[2])
    cr = rel["cruzamento"]
    print(json.dumps({
        "chave_do_cruzamento": rel["chave"],
        "formato_dos_tickets": rel["tickets_formato"],
        "clientes_no_crm": int(len(base)),
        "bateram_exato": cr["exatos"],
        "bateram_por_nome_parecido": cr["aproximados"],
        "no_crm_sem_nenhum_ticket": cr["sem_ticket"],
        "nos_tickets_mas_nao_no_crm": cr["so_nos_tickets"],
        "sinais_usados": [subz.NOMES_SINAIS[s] for s in rel["sinais_usados"]],
        "avisos": rel["avisos"],
        "colunas_crm": rel["colunas_crm"],
        "colunas_tickets": rel["colunas_tickets"],
    }, ensure_ascii=False, indent=2, default=str))
