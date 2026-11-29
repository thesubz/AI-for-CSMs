# AI for CSMs · health score da carteira com z-score

🇧🇷 Português · [🇺🇸 English](../en/README.md)

Do export do CRM até a lista de contas para agir esta semana. Um notebook que ensina o método passo a passo e uma skill do Claude que faz tudo por você: acha as contas fora da curva e propõe uma ação para cada uma.

Por [@thesubz.ai](https://www.instagram.com/thesubz.ai). Todos os dados deste repositório são fictícios.

## Comece aqui: escolha um caminho

| caminho | o que você ganha | precisa de | tempo |
|---|---|---|---|
| **[A. Claude.ai](#a-usar-no-claudeai-sem-instalar-nada)** | a análise da sua carteira com plano de ação | conta no Claude | 2 min |
| **[B. Google Colab](#b-ver-o-passo-a-passo-no-google-colab)** | o passo a passo rodando no navegador | conta Google | 1 min |
| **[C. Seu computador](#c-rodar-no-seu-computador)** | notebook e skill locais (Claude Code) | Python | 5 min |

### A. Usar no Claude.ai (sem instalar nada)

1. Baixe a skill: **[subz-carteira.zip](https://github.com/thesubz/AI-for-CSMs/raw/main/ptbr/subz-carteira.zip)** (não precisa descompactar).
2. No Claude, vá em **Settings › Capabilities** e ligue **Code execution and file creation** (no layout novo: *Create and edit files*).
3. Vá em **Customize › Skills**, clique em **+**, depois **Create skill › Upload a skill**, e envie o `.zip`.
4. Abra uma conversa nova e diga:
   - *"roda a análise da carteira com os dados de exemplo"* para ver funcionando com 30 contas fictícias;
   - *"quero analisar minha carteira"* e anexe seus exports (Excel ou CSV). A skill pergunta o que precisa.

Os nomes dos menus podem mudar; o guia oficial está em [support.claude.com](https://support.claude.com/en/articles/12512180-use-skills-in-claude). Em planos Team e Enterprise, um admin pode precisar liberar Skills antes.

**O que exportar das suas ferramentas** (o que tiver; a análise roda com o que existir):

| base | colunas |
|---|---|
| **CRM** (uma linha por conta) | ID da conta, nome, MRR, data de renovação, plano |
| **Uso** (produto ou CRM) | logins ou eventos dos últimos 30 dias e dos 30 anteriores, funcionalidades ativas |
| **Suporte** (relatório por conta) | tickets abertos, tickets de alta prioridade, tempo médio de resolução |

As bases se juntam pelo ID da conta, então ele precisa ser o mesmo em todas. Veja um [exemplo de resposta da skill](.claude/skills/subz-carteira/exemplos/exemplo_de_resposta.md).

### B. Ver o passo a passo no Google Colab

[![Abrir no Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/thesubz/AI-for-CSMs/blob/main/ptbr/health_score_passo_a_passo.ipynb)

Clique no botão e use o menu **Ambiente de execução › Executar tudo**. O notebook baixa os dados de exemplo sozinho. Para usar os seus dados, suba seus Excel na pasta `dados/` (ícone de pasta, à esquerda) e ajuste os nomes das colunas no passo 2.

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

### C. Rodar no seu computador

Baixe o repositório (botão verde **Code › Download ZIP** no GitHub, ou `git clone https://github.com/thesubz/AI-for-CSMs.git`) e, num terminal:

```bash
cd AI-for-CSMs/ptbr
python -m pip install -r requirements.txt
python -m notebook health_score_passo_a_passo.ipynb
```

**Com o Claude Code:** abra o Claude Code dentro da pasta `ptbr/` e peça *"analisa minha carteira"*. A skill está em `.claude/skills/subz-carteira/` e carrega sozinha. Para usar em qualquer pasta, copie essa pasta para `~/.claude/skills/`.

Para testar só a conta, sem o Claude, de dentro da pasta `ptbr/`:

```bash
python .claude/skills/subz-carteira/scripts/health_score.py rodar --config .claude/skills/subz-carteira/exemplos/config_exemplo.json
```

## O método em uma linha

Para cada sinal de risco (queda de uso, pouca adoção, tickets abertos, tickets urgentes, suporte lento), o **z-score** mede quanto a conta foge da média da carteira. A **média ponderada** desses z é o risco da conta, que vira um **health score** de 0 a 100 (50 = conta típica). Vermelho + renovação em até 75 dias = **agir esta semana**.

```
Excel ──► limpar ──► juntar ──► z-score por sinal ──► média ponderada ──► health score ──► decisão ──► lista
```

A skill faz a mesma conta e conduz a conversa: acha seus exports, confirma as colunas com você, pergunta os pesos (*"quer dar mais peso para tickets?"*), roda o score e propõe uma ação por conta, com os números de cada uma.

## O que tem nesta pasta

```
ptbr/
├── subz-carteira.zip                  a skill pronta para enviar no Claude.ai
├── health_score_passo_a_passo.ipynb   notebook passo a passo
├── dados/                             exports fictícios (CRM e tickets, em Excel)
├── requirements.txt
├── .claude/skills/subz-carteira/      a skill (mesmo conteúdo do .zip)
│   ├── SKILL.md                       o roteiro que o Claude segue
│   ├── scripts/health_score.py        a conta (inspecionar + rodar)
│   ├── referencias/playbook.md        ações por motivo de risco
│   └── exemplos/                      dados, config e resposta de exemplo
└── resultado/                         gerado ao rodar (fora do git)
```

## Cuidados

- O health score é um **termômetro de prioridade relativo à sua carteira**, não uma previsão de churn. Ele compara as contas entre si: se a carteira inteira estiver mal, o z-score não mostra.
- Com menos de 10 contas o z-score oscila muito.
- No Claude.ai, os arquivos que você anexa vão para a sua conversa com o Claude; antes de usar dados reais de clientes, confira a política da sua empresa. No notebook e no Claude Code, a conta roda no seu computador.
- Não suba exports reais para este repositório.
