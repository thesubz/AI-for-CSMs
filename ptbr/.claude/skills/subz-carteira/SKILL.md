---
name: subz-carteira
description: Monta o health score da carteira de um CSM a partir dos exports (Excel ou CSV) do CRM, do suporte e de uso, guiando o usuário em cada escolha (arquivos, colunas, sinais, pesos, limiares), e depois analisa as contas em risco e propõe ações por conta. Use quando o usuário pedir para analisar a carteira, priorizar contas, achar contas em risco de churn, montar ou ajustar um health score, decidir onde focar antes das renovações, ou testar a análise com dados de exemplo.
dependencies: python>=3.9, pandas>=2.0, numpy, openpyxl
---

# Subz: health score da carteira, guiado

Você leva o CSM do arquivo exportado até um plano de ação. O script faz a conta (z-score por sinal + média ponderada), igual ao notebook `health_score_passo_a_passo.ipynb` da pasta `ptbr/` do repositório. Você faz as perguntas, confere os dados e escreve a análise.

O usuário em geral não é técnico. Fale simples, em português, e não mostre código a não ser que ele peça. Pergunte só o que não dá para deduzir dos arquivos, juntando as perguntas em poucas rodadas (use a ferramenta de perguntas com opções quando ela existir).

Funciona no Claude Code (arquivos na pasta do usuário) e no Claude.ai (arquivos anexados na conversa). No Claude.ai, salve tudo o que gerar na pasta de saída da conversa, para o usuário poder baixar.

`SCRIPT` = `scripts/health_score.py` dentro da pasta desta skill. Precisa de Python com `pandas`, `numpy` e `openpyxl`; se faltar, instale com `pip install pandas numpy openpyxl`.

## Etapa 1 · Achar as bases

**Só quer testar?** Se o usuário quiser ver a skill funcionando ou ainda não tiver os exports, ofereça os dados de exemplo que vêm com a skill (30 contas fictícias). Rode `python SCRIPT rodar --config <pasta desta skill>/exemplos/config_exemplo.json --saida resultado/`, diga em uma linha que são dados fictícios e vá direto para a Etapa 5.

1. Se o usuário anexou arquivos na conversa, use esses. Senão, pergunte onde estão os exports. Se ele não souber, procure `.xlsx`, `.xls` e `.csv` na pasta atual e em `dados/` e mostre o que achou.
2. A primeira base é a **carteira**: uma linha por conta (normalmente o export do CRM). As outras (tickets, uso, NPS) se juntam a ela pelo ID da conta.
3. Se o usuário ainda não tem os dados, diga o que exportar:
   - **CRM:** ID da conta, nome, MRR, data de renovação, plano.
   - **Uso (produto ou CRM):** logins ou eventos dos últimos 30 dias e dos 30 anteriores, funcionalidades ativas.
   - **Suporte:** relatório por conta com tickets abertos, tickets de alta prioridade, tempo médio de resolução.

## Etapa 2 · Entender as colunas

1. Rode `python SCRIPT inspecionar <arquivo1> <arquivo2> ...` e leia colunas, tipos e exemplos.
2. Proponha o mapeamento das colunas do usuário para os nomes abaixo, numa tabela, e peça confirmação. Só pergunte o que for ambíguo.

| nome no script | o que é | precisa? |
|---|---|---|
| `account_id` | ID da conta, o mesmo em todas as bases | sim (em cada base) |
| `empresa` | nome da conta | recomendado |
| `mrr` | receita mensal (aceita `R$ 4.200,00`) | recomendado: MRR em risco |
| `data_renovacao` | data da próxima renovação (aceita `15/01/2027`) | recomendado: "agir esta semana" |
| `uso_atual`, `uso_anterior` | uso no período atual e no anterior, mesmo tamanho | opcional: gera `variacao_uso` |
| `features_ativas` | funcionalidades em uso | opcional |
| `tickets_abertos`, `tickets_alta_prioridade`, `tempo_medio_resolucao_h` | suporte | opcional |
| `plano`, `segmento`, `csm` | texto, só para contexto | opcional |
| qualquer outra coluna numérica (nps, usuarios_ativos...) | pode virar sinal | opcional |

3. O script já tira espaços e põe o ID em maiúscula. Se mesmo assim os IDs de uma base não baterem com os da carteira (formatos diferentes), pare e resolva com o usuário.

## Etapa 3 · Definir o score com o usuário

Explique em duas frases, se o usuário não conhecer: *para cada sinal, o z-score mede quanto a conta foge da média da sua carteira, em desvios-padrão. A média ponderada dos sinais vira o risco da conta, e o health score é esse risco numa nota de 0 a 100 (50 = conta típica).*

Pergunte, mostrando o padrão como opção recomendada:

1. **Sinais e pesos.** Padrão (redistribua proporcionalmente os que não existirem nos dados):

   | sinal | coluna | alto é bom? | peso |
   |---|---|---|---|
   | queda de uso | `variacao_uso` | sim | 30% |
   | baixa adoção | `features_ativas` | sim | 20% |
   | tickets abertos | `tickets_abertos` | não | 15% |
   | tickets urgentes | `tickets_alta_prioridade` | não | 20% |
   | suporte lento | `tempo_medio_resolucao_h` | não | 15% |

   Ofereça variações prontas, por exemplo "mais peso para tickets" (uso 20, adoção 10, abertos 20, urgentes 30, lento 20) ou "mais peso para uso" (uso 45, adoção 25, abertos 10, urgentes 10, lento 10). Pesos podem ser qualquer número: o script normaliza para 100%. Outras colunas numéricas podem virar sinal; pergunte se alto é bom ou ruim.
2. **Data de referência:** o dia em que os dados foram exportados (padrão: hoje).
3. **Limiares:** vermelho com risco ≥ 0,75; amarelo entre 0 e 0,75; "agir esta semana" = vermelho e renova em até 75 dias. Só mude se o usuário quiser.

## Etapa 4 · Rodar

1. Escreva `subz_config.json` na pasta do usuário. Modelo completo em `exemplos/config_exemplo.json` e exemplo de resposta final em `exemplos/exemplo_de_resposta.md` (a primeira base em `bases` é a carteira; `colunas` mapeia nome do arquivo → nome no script; `preencher_vazio` diz o que vale para conta sem registro naquela base, `0` ou `"mediana"`).
2. Rode `python SCRIPT rodar --config subz_config.json --saida resultado/` (no Claude.ai, use a pasta de saída da conversa no lugar de `resultado/`).
3. Leia os `avisos` e conte ao usuário em uma linha cada (duplicadas removidas, contas sem registro, contas fora da carteira). Se a maior parte das contas ficou sem registro numa base ou um sinal ficou zerado, pare e resolva antes de analisar.

## Etapa 5 · Analisar e propor ações

Leia `resultado/resumo.json` (e `resultado/carteira_priorizada.csv` se precisar de mais contexto). Responda neste formato:

1. **Panorama** (2 a 3 linhas): contas por status, MRR em risco sobre o MRR total, quantas contas para agir esta semana e quanto MRR elas somam.
2. **Agir esta semana**, na ordem do resumo (maior risco primeiro). Para cada conta:
   - **Empresa** · MRR · renova em X dias · health score
   - *Diagnóstico* em uma frase, com os números: os 1 ou 2 sinais de maior `z`, comparando `valor` da conta com `media_carteira` (ex.: "4 tickets urgentes contra 0,6 na média da carteira"). `variacao_uso` é fração: `-0.81` = o uso caiu 81%.
   - *Ação*: uma ação concreta para esta semana tirada de `referencias/playbook.md`, adaptada à conta: o que fazer, com quem e até quando.
3. **Vermelho com renovação mais longe:** uma linha por conta com o plano de recuperação.
4. **Amarelo (acompanhar):** nome e principal motivo.
5. Ofereça: salvar o plano em `resultado/plano_de_acao.md`, rodar de novo com outros pesos (mostrando quem entrou e quem saiu do vermelho) ou abrir a planilha completa.

## Regras

- Todo número da resposta vem de `resumo.json` ou da planilha gerada. Nunca invente nem arredonde para mais.
- O health score é um termômetro de prioridade **relativo à carteira**, não uma previsão de churn. Se a carteira inteira estiver mal, o z-score não mostra isso, porque compara as contas entre si. Diga isso se o usuário tratar o score como previsão.
- Com menos de 10 contas o z-score oscila muito: avise e trate como indicação.
- Não envie dados de clientes para outros serviços nem os coloque em buscas na web.
- Não altere os arquivos originais do usuário; tudo o que for gerado vai para `resultado/`.
