# Como o Subz calcula o health score e o z-score

## 1. Nota de cada sinal (0 a 100)

Para cada cliente, cada sinal vira uma nota comparando com o resto da carteira (percentil):
nota 100 = melhor cliente da carteira naquele sinal, nota 0 = pior.

| Sinal | Peso | Melhor quando |
|---|---|---|
| Variação de uso (30d vs 30d anteriores) | 30% | maior |
| Features ativas | 20% | maior |
| Tickets urgentes (alta prioridade) | 20% | menor |
| Tickets abertos | 15% | menor |
| Tempo médio de resolução | 15% | menor |

Se um sinal não existir nas bases, ele sai e os pesos dos outros são redistribuídos.

## 2. Health score

Média ponderada das notas. Vai de 0 a 100.

## 3. Z-score do health score

z = (health score do cliente − média da carteira) ÷ desvio-padrão da carteira

O z diz quantos desvios-padrão o cliente está longe da média da carteira:
- z = 0: na média;
- z = −1: um desvio abaixo (numa curva normal, só ~16% dos clientes ficam abaixo disso);
- z = −2: dois desvios abaixo (~2%).

## 4. Classificação

- **Fora da curva (vermelho):** z ≤ −1
- **Atenção (amarelo):** −1 < z ≤ −0,5
- **Saudável (verde):** z > −0,5

**Agir esta semana:** fora da curva e renovação nos próximos 75 dias.

Por que z do health score e não só o health score? Porque cada carteira tem a sua régua. Um health 40 pode ser normal numa carteira e péssimo em outra. O z compara o cliente com os seus outros clientes.
