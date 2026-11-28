# subz-carteira 🤖

Skill para o Claude que analisa a carteira de um CSM e mostra **quais clientes estão fora da curva antes da renovação**.

Você manda duas bases, o export do CRM e a base de tickets, e ela:

1. **te guia**: diz o que precisa, confere se os clientes batem nas duas bases e avisa o que ficou de fora;
2. calcula o **health score** de cada cliente;
3. calcula o **z-score do health score**, pra achar quem está muito abaixo da média da sua própria carteira;
4. devolve as contas fora da curva, o MRR em jogo e quem renova primeiro, com o principal motivo de cada uma.

Feita pelo [@thesubz.ai](https://instagram.com/thesubz.ai), conteúdo de dados e IA para CSMs.

## Instalar no Claude

1. Baixe o **`subz-carteira.zip`** deste repositório.
2. No Claude, vá em **Settings › Capabilities** e ligue **Code execution and file creation** (no layout novo: *Create and edit files*).
3. Vá em **Customize › Skills**, clique em **+**, depois **Create skill › Upload a skill**, e envie o `.zip`.
4. Abra uma conversa e diga: *"quero analisar minha carteira"*. A skill te pede os arquivos e explica o que precisa.

Os nomes dos menus podem mudar; o guia oficial está em [support.claude.com](https://support.claude.com/en/articles/12512180-use-skills-in-claude). Em planos Team e Enterprise, um admin pode precisar liberar Skills antes.

## O que você precisa

Duas bases, em **CSV ou Excel**, **as duas com o nome do cliente** (ou o mesmo ID). É por essa coluna que as bases são cruzadas. Diferenças pequenas no nome (maiúscula, acento, "Ltda", "S.A.") são resolvidas sozinhas.

| Base | Colunas que ajudam |
|---|---|
| **CRM** (uma linha por cliente) | cliente, MRR (ou ARR), data de renovação, uso nos últimos 30 dias, uso nos 30 dias anteriores, features ativas |
| **Tickets** | um ticket por linha (cliente, status, prioridade, criado em, resolvido em) **ou** uma linha por cliente já somada (abertos, urgentes, tempo médio de resolução) |

Faltou alguma coluna? A análise roda com o que tiver e avisa o que ficou de fora.

Quer testar antes? Use os arquivos da pasta `exemplos/` (40 clientes inventados, tickets um por linha, com alguns nomes escritos diferente de propósito).

## Como o cálculo funciona

**1. Nota de cada sinal (0 a 100).** Cada sinal vira uma nota comparando o cliente com o resto da carteira (percentil): 100 = melhor da carteira, 0 = pior.

| Sinal | Peso | Melhor quando |
|---|---|---|
| Variação de uso (30d vs 30d anteriores) | 30% | maior |
| Features ativas | 20% | maior |
| Tickets urgentes | 20% | menor |
| Tickets abertos | 15% | menor |
| Tempo médio de resolução | 15% | menor |

**2. Health score** = média ponderada das notas.

**3. Z-score do health** = (health do cliente − média da carteira) ÷ desvio-padrão da carteira. Diz quantos desvios o cliente está longe da média.

**4. Classificação:** z ≤ −1 → **fora da curva**; entre −1 e −0,5 → **atenção**; acima → saudável. **Agir esta semana** = fora da curva e renovando em até 75 dias.

Por que o z e não só o health? Porque cada carteira tem a sua régua: um health 40 pode ser normal numa carteira e péssimo em outra. O z compara o cliente com os seus outros clientes.

É um termômetro de prioridade, não uma previsão de churn. Detalhes em `subz-carteira/referencia/metodo.md`.

## Rodar sem o Claude

```
pip install pandas numpy openpyxl
python subz-carteira/scripts/verificar.py exemplos/crm_export.csv exemplos/tickets.csv
python subz-carteira/scripts/analisar.py exemplos/crm_export.csv exemplos/tickets.csv --saida resultado/
```

## Privacidade

A análise roda dentro do ambiente do Claude (ou na sua máquina, se rodar os scripts). Os dados de exemplo são 100% fictícios. Antes de usar dados reais de clientes, confira a política da sua empresa.

## Licença

MIT
