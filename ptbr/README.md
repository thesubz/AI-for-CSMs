# AI for CSMs · health score da carteira com z-score

🇧🇷 Português · [🇺🇸 English](../en/README.md)

Tudo o que você precisa está nesta pasta (`ptbr/`): o notebook, os dados de exemplo e a skill.

Do export do CRM até a lista de contas para agir esta semana, de dois jeitos:

1. **Aprender o método:** um Jupyter Notebook que faz tudo passo a passo em pandas.
2. **Automatizar:** uma skill do Claude que faz a mesma conta guiando você e depois analisa as contas e propõe ações.

Por [@thesubz.ai](https://www.instagram.com/thesubz.ai). Todos os dados deste repositório são fictícios.

## O método em uma linha

Para cada sinal de risco (queda de uso, pouca adoção, tickets abertos, tickets urgentes, suporte lento), o **z-score** mede quanto a conta foge da média da carteira. A **média ponderada** desses z é o risco da conta, que vira um **health score** de 0 a 100 (50 = conta típica). Vermelho + renovação em até 75 dias = **agir esta semana**.

```
Excel ──► limpar ──► juntar ──► z-score por sinal ──► média ponderada ──► health score ──► decisão ──► lista
```

## 1. Notebook: [`health_score_passo_a_passo.ipynb`](health_score_passo_a_passo.ipynb)

| passo | o que faz |
|---|---|
| 1. Carregar | lê `dados/crm_export.xlsx` e `dados/tickets.xlsx` |
| 2. Limpar | renomeia colunas, padroniza IDs, converte `R$ 4.200,00` e `15/01/2027`, remove duplicadas |
| 3. Juntar | `merge` CRM + tickets (conta sem ticket vira 0) |
| 4. Métricas | variação de uso e dias para renovar |
| 5. Z-score | um z por sinal, todos com "positivo = pior" |
| 6. Média ponderada | pesos editáveis → `z_risco` → health score 0 a 100 |
| 7. Decisão | verde / amarelo / vermelho, principal motivo, agir esta semana |
| 8. Lista | carteira ordenada por risco, exportada para `resultado/` |
| 9. Próximo passo | prompt para o Claude analisar a lista |

Resultado com os dados de exemplo: **8 de 30 contas em vermelho, R$ 46.450 de MRR em risco**, todas renovando nos próximos 75 dias.

```bash
cd ptbr
pip install -r requirements.txt
jupyter notebook health_score_passo_a_passo.ipynb
```

Também abre direto no VS Code ou no Google Colab (suba a pasta `dados/` junto).

## 2. Skill do Claude: [`subz-carteira`](.claude/skills/subz-carteira/SKILL.md)

A skill conduz a conversa:

1. acha seus exports (Excel ou CSV) e mostra as colunas;
2. mapeia as colunas para os sinais e confirma com você;
3. pergunta os pesos ("quer dar mais peso para tickets?"), a data de referência e os limiares;
4. roda o score (`scripts/health_score.py`, mesma conta do notebook);
5. analisa as contas em risco e propõe uma ação por conta, com os números de cada uma.

Veja um [exemplo de resposta](.claude/skills/subz-carteira/exemplos/exemplo_de_resposta.md).

**Claude Code:** clone este repositório, entre na pasta `ptbr/`, abra o Claude Code ali e peça *"analisa minha carteira"*. A skill já está em `ptbr/.claude/skills/` e carrega sozinha. Para usar em qualquer pasta, copie `subz-carteira/` para `~/.claude/skills/`.

**Claude.ai / app:** compacte a pasta `subz-carteira/` em um `.zip` e envie na área de Skills das configurações do Claude.

Quer testar sem seus dados? De dentro da pasta `ptbr/`, a skill roda com os exemplos:

```bash
python .claude/skills/subz-carteira/scripts/health_score.py rodar --config .claude/skills/subz-carteira/exemplos/config_exemplo.json
```

## O que tem nesta pasta

```
ptbr/
├── health_score_passo_a_passo.ipynb   notebook passo a passo
├── dados/                             exports fictícios (CRM e tickets, em Excel)
├── requirements.txt
├── .claude/skills/subz-carteira/
│   ├── SKILL.md                       o roteiro que o Claude segue
│   ├── scripts/health_score.py        a conta (inspecionar + rodar)
│   ├── referencias/playbook.md        ações por motivo de risco
│   └── exemplos/                      config e resposta de exemplo
└── resultado/                         gerado ao rodar (fora do git)
```

## Cuidados

- O health score é um **termômetro de prioridade relativo à sua carteira**, não uma previsão de churn. Ele compara as contas entre si: se a carteira inteira estiver mal, o z-score não mostra.
- Com menos de 10 contas o z-score oscila muito.
- Os dados dos seus clientes ficam na sua máquina. Não suba exports reais para este repositório.
