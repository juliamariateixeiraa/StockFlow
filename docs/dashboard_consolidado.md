# Dashboard Consolidado — StockFlow

Sprint 8 (23/11 a 29/11). Requisito 6: versão integrada do dashboard, com dados e visualizações funcionando de ponta a ponta, e as decisões visuais e os insights até aqui.

- **Código:** `stockflow_final/` (como rodar no [README](../README.md#dashboard))
- **Publicação:** https://avdstockflow.streamlit.app/ (Streamlit Community Cloud)

## O que foi integrado

Até a Sprint 7 havia dois apps separados: o dashboard inicial (`experiments/dashboard_inicial/`), que lia as tabelas Gold, e uma primeira versão do `stockflow_final/`, com login e envio de planilha, mas com outra previsão e uma regra de reposição simplificada. Na Sprint 8 eles viraram um app só, em que todas as telas usam o mesmo modelo.

```
Planilha / Gold  →  modelo.py (previsão + reposição)  →  páginas do dashboard
```

| Página | Pergunta que responde | Dados |
|---|---|---|
| **Panorama** | Como a demanda e as vendas se comportam no tempo, por categoria, loja e dia da semana? | `data/gold/vendas_analise.parquet` |
| **Reposição** | O que comprar hoje, quanto e por quê? | `data/gold/reposicao.parquet` e `reposicao_previsao_diaria.parquet`, recalculados com os parâmetros escolhidos |
| **Teste com seus dados** | E se fosse a planilha da minha loja? | Planilha enviada (CSV, Excel ou Parquet), processada só na sessão |

- `stockflow_final/modelo.py` tem a previsão (regressão linear com calendário) e a reposição (estoque de segurança com ajuste AR(1), ponto de pedido, quantidade sugerida e alerta), com as mesmas contas do `notebooks/03_reposicao.ipynb`.
- Os testes (`tests/test_stockflow_final.py`) conferem que o módulo **reproduz exatamente** as tabelas Gold do notebook: σ, ρ, previsão diária, quantidade sugerida e alerta dos 100 itens. Assim, o que aparece na tela é o que foi validado no notebook.
- Ao mudar prazo, revisão ou nível de serviço, a página recalcula a recomendação na hora.

### O que saiu e por quê

| Saiu | Motivo |
|---|---|
| Login com contas em SQLite | Nenhum requisito pede contas. No Streamlit Community Cloud o banco local é apagado a cada reinício, então o avaliador poderia não conseguir entrar. |
| Escolha automática entre os 7 métodos da Sprint 4 | O app mostrava uma previsão diferente da que o notebook 03 validou. Agora o app usa só a regressão com calendário, a que teve o menor erro na comparação da Sprint 4. |
| Regra de reposição simplificada (sem σ) | Não tinha o estoque de segurança calculado a partir do erro do modelo, que é a parte testada no notebook 03. |

## Decisões visuais

| Decisão | Por quê |
|---|---|
| **Cada seção é uma pergunta** ("Quais itens estão abaixo do ponto de pedido?", "De onde vem a sugestão de um item?") | Guia a leitura como uma narrativa: situação → o que fazer → por quê. |
| **Indicadores no topo** (itens críticos, pedir agora, unidades, valor) | É a primeira coisa que a gestora precisa saber; os detalhes vêm depois. |
| **Verde para demanda, azul para vendas** | Par que daltônicos distinguem. As cores mantêm o mesmo significado em todas as páginas. |
| **Vermelho e âmbar reservados para alertas**, sempre com rótulo e símbolo (▲ Crítico, ● Pedir agora, ○ OK) | Cor como atributo pré-atentivo: o olho vai direto para o que é urgente. O símbolo garante a leitura sem depender da cor. |
| **Itens OK em cinza** | Deixa os itens em alerta se destacarem no gráfico de dispersão. |
| **Linha tracejada "estoque = ponto de pedido"** no gráfico de dispersão | Transforma a regra em geometria: quem está abaixo da linha precisa pedir. |
| **Faixa sombreada no gráfico do item** mostrando os dias que o pedido cobre | Liga o parâmetro (prazo + revisão) ao que ele significa no tempo. |
| **Conta da sugestão escrita ao lado do gráfico** (demanda prevista + segurança − estoque = comprar) | Explicabilidade: a gestora vê de onde vem cada número e o que pesa na previsão. |
| **Valores sempre em unidades e reais**, formato brasileiro | Decisão do planejamento: nada de valores padronizados na tela. |
| **Filtros e parâmetros na barra lateral** | Todos os controles num lugar só; o conteúdo fica na área principal. |
| **Lista de compras exportável** (CSV e Parquet) | A saída do sistema é uma ação: levar a lista ao fornecedor. |

Identidade visual centralizada em `stockflow_final/tema.py` (cores, fonte Inter, template dos gráficos).

## Insights até aqui

### Sobre a demanda (EDA, Sprint 3)

1. **A epidemia é o padrão mais forte da série.** Nos 6 blocos de epidemia, a demanda cai cerca de 38% (de 112,9 para 70,2 unidades por item) e volta ao nível anterior quando o bloco termina.
2. **A promoção aumenta a demanda em 30%, mas o estoque não acompanha.** Com promoção, a ruptura quase dobra (20,8% contra 11,8% dos dias). O que pesa é ter promoção, não o tamanho do desconto.
3. **Dia da semana e fim de semana não mudam a demanda** (teste t, p = 0,82). A estação muda: o verão tem demanda cerca de 15% maior que a primavera.
4. **A ruptura depende da política de estoque, não da instabilidade da demanda.** A cobertura de estoque é o melhor indicador: com menos de 2 dias de cobertura estão 35% dos dias e 95% das rupturas. Itens com ~1,4 dia de estoque faltam em 29% dos dias; itens com ~4,5 dias, em 5%.
5. **A base tem 14,7% de dias com ruptura**, quase o dobro da média do varejo (8,3%, Matriz CSD). É o problema que o StockFlow resolve.

### Sobre a previsão (Sprint 4)

6. **A regressão com calendário teve o menor erro** entre os 7 métodos comparados (WAPE de 25,3%, 12,9% e 12,5% nos horizontes de 7, 14 e 30 dias), empatada com a Ridge, e é a mais fácil de explicar.
7. **O modelo não conhece a epidemia nem promoções futuras.** Na epidemia, ele prevê demais, o que gera sobra de estoque, e não falta. Em semana de promoção, o painel avisa para reforçar o pedido.

### Sobre a reposição (Sprint 6)

8. **O estoque de segurança cumpre o que promete.** Testado em dados que não entraram no cálculo, o nível de serviço observado foi de 95,9% para os 95% prometidos.
9. **A fórmula padrão precisou de um ajuste.** Os erros de dias seguidos se somam (autocorrelação de ~0,2, puxada pela epidemia). Sem o ajuste AR(1), a regra entregava menos que 95%.
10. **A regra reduz a falta de produto.** No backtest dos últimos 84 dias, a reposição real da base deixou faltar produto em 14,3% dos dias. Com a regra do StockFlow, a falta cai para 3,4% (revisão diária, com 24% menos estoque), 1,3% (a cada 3 dias) ou 0,6% (semanal, com mais que o dobro de estoque).
11. **O prazo do fornecedor muda os alertas; o período de revisão muda o estoque.** Com o prazo de 1 dia da base, 37 dos 100 itens pedem compra em 30/01/2024 (11 críticos). Com 3 dias, a maioria entra em alerta. É o parâmetro que a gestora mais precisa informar certo.

### Limitações

- **Os dados são sintéticos.** A escala (cerca de 100 unidades por dia por item, R$ 4,7 milhões de compra sugerida), a curva ABC achatada (59 de 100 itens fazem 80% da receita) e a relação quase perfeita entre preço e demanda dentro de cada item não acontecem em loja real. Os números mostram o comportamento do método, não um resultado garantido.
- **Produtos e lojas não têm nome**, só códigos (`S001`, `P0001`), e o mesmo código de produto tem categoria diferente em cada loja.
- Na página "Teste com seus dados", a venda registrada é usada como demanda. Em dias de falta de produto, ela subestima a procura real.

## Capturas

**Panorama**

![Panorama](img/sprint8_panorama.png)

**Reposição**

![Reposição](img/sprint8_reposicao.png)

## Próximos passos (Sprint 9)

- Testes de uso e registro do que foi validado e ajustado (requisito 7).
- Visual: a interface ainda parece vazia e muito branca; reforçar contraste, agrupar seções em cartões e aproveitar melhor o espaço.
- Gráficos: a última semana incompleta derruba a linha no fim do gráfico de evolução; no gráfico estoque × ponto de pedido, os pontos ficam espremidos à esquerda.
