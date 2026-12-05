# Relatório de Testes e Correções — Sprint 9

**Período:** 30/11 a 06/12/2026
**Entrega relacionada:** Requisito 7 — Versão Quase Final (Validação Funcional) e Requisito 9 — Documentação Final (parte de testes e capturas)
**Status:** concluído — 33 testes automatizados passando e três interfaces abrindo sem exceção

## 1. Objetivo

Esta sprint verificou as funcionalidades principais do StockFlow, corrigiu os erros
críticos encontrados e organizou a documentação produzida até aqui. O foco foi
demonstrar que a solução foi **testada e ajustada**, não apenas construída.

Foram verificadas as duas frentes do projeto:

| Frente | Caminho | O que é |
|---|---|---|
| Dashboard analítico | `experiments/dashboard_inicial/` | Leituras de demanda/vendas (Panorama) e reposição (Reposição), lendo a camada Gold |
| Aplicação web | `stockflow_final/` | Login, importação de planilha, previsão por produto e sugestão de compra, com banco SQLite local |
| Estudo de previsão | `experiments/sprint4_previsao/` | Comparação acadêmica de 7 métodos de previsão |

## 2. Ambiente de execução

| Item | Versão |
|---|---|
| Sistema operacional | Windows 11 |
| Python | 3.12.10 |
| pandas | 2.3.3 |
| NumPy | 2.5.5 |
| Streamlit | 1.67.0 |
| PyArrow | 24.0.0 |
| statsmodels | 0.14.x |
| pytest | 8.x |

## 3. Como reproduzir

Na raiz do projeto, no PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt

# suíte completa
python -m pytest tests -q

# dashboard analítico
streamlit run experiments/dashboard_inicial/app.py

# aplicação web (em outro terminal)
streamlit run stockflow_final/app.py
```

O banco da aplicação web pode ser apontado para outro arquivo com a variável de
ambiente `STOCKFLOW_DB`, o que permite testar sem tocar no banco real.

## 4. Resultado da suíte

```
33 passed, 2 warnings in 9.98s
```

| Arquivo | Testes | Cobre |
|---|---:|---|
| `tests/test_stockflow_web.py` | 10 | Contas, senhas e isolamento; validação de planilha; previsão e reposição; série com lacunas; ARIMA e escolha automática; importação/exportação Parquet; colunas originais Silver/Gold e lojas; limite de linhas; rejeição do relatório de reposição como histórico |
| `tests/test_core_extras.py` | 8 | Banco configurável por ambiente; cadastro e duplicidade; hash de senha com sal; arquivo vazio/extensão/datas inválidas; colunas equivalentes; isolamento e exclusão em cascata; validação de previsão e reposição; exportação Parquet |
| `tests/test_dados_gold.py` | 6 | Volumes Bronze/Silver/Gold; 760 dias e 100 séries; regra de ruptura; defasagens e cobertura sem usar o próprio dia; tabela de reposição; previsão diária de 30 dias |
| `tests/test_reposicao.py` | 5 | Desvio do erro com/sem autocorrelação; classificação Crítico/Pedir agora/OK; custo e quantidade não negativa; reprodução do notebook com os parâmetros padrão |
| `tests/test_dashboard.py` | 4 | Abertura do dashboard, das páginas Panorama e Reposição e da tela de acesso do app web, sem exceção |

Os 2 avisos restantes vêm de um `DeprecationWarning` interno do pandas no
`resample` da página Panorama; não afetam o resultado e não são código do projeto.

## 5. Erros críticos encontrados e corrigidos

| # | Problema | Impacto | Correção |
|---|---|---|---|
| 1 | A suíte apontava para a pasta `stockflow_web`, mas o app está em `stockflow_final` | Todos os testes falhavam na importação (`ModuleNotFoundError: core`) | Caminho corrigido em `tests/test_stockflow_web.py` |
| 2 | `reposicao()` acessava `vendas['estoque_atual']` antes de verificar se a coluna existia | Erro cru `KeyError` em vez da mensagem orientativa | Checagem de coluna com `ValueError` explicativo |
| 3 | Importação aceitava colunas equivalentes (ex.: `produto` e `produto_id`) e renomeava em silêncio | Risco de misturar dados e perder a loja | Validação que rejeita colunas duplicadas/equivalentes |
| 4 | O caminho do SQLite era fixo no código | Difícil testar e publicar sem alterar o repositório | `STOCKFLOW_DB` e `caminho_banco()` resolvidos em tempo de chamada |
| 5 | `pd.Timedelta(days=1)` gerava `DeprecationWarning` no motor de previsão | Ruído e risco de quebra em versões futuras | Trocado por `pd.DateOffset(days=1)` no `core.py` e no `motor.py` |
| 6 | `use_container_width=True`, removido nas versões novas do Streamlit | Componentes poderiam parar de renderizar | Trocado por `width='stretch'` nas páginas e no estudo da Sprint 4 |
| 7 | Cálculo de reposição duplicado dentro da página | Difícil testar e sujeito a divergência | Extraído para `experiments/dashboard_inicial/reposicao_calc.py` e coberto por testes |
| 8 | Dependências do app divergentes e sem ferramenta de teste | Instalação inconsistente | `streamlit>=1.50` unificado e `requirements-dev.txt` criado |
| 9 | Banco local podia entrar no controle de versão | Risco de vazar dados de teste | `db/*.sqlite3*` adicionado ao `.gitignore` |

## 6. Contratos de dados validados

Os testes de dados garantem que os números divulgados na documentação continuam
verdadeiros após as correções:

| Verificação | Resultado |
|---|---|
| Silver → Gold sem perda de linhas | 76.000 linhas em ambas |
| Período coberto | 01/01/2022 a 30/01/2024 (760 dias) |
| Séries loja × produto | 5 lojas × 20 produtos = 100 séries |
| Chave `data × loja × produto` | sem duplicidade e sem nulo |
| Dias com ruptura | 11.200 linhas = 14,7% da base |
| Regra de ruptura | `venda ≥ estoque` ou `demanda > estoque` |
| Defasagens e média móvel | usam somente dias anteriores |
| Tabela de reposição | 100 linhas, uma por item, referência 30/01/2024 |
| Alertas padrão | 63 OK, 26 Pedir agora, 11 Crítico |
| Previsão diária | 30 dias por item (3.000 linhas), 30/01 a 28/02/2024 |
| Cálculo da página vs. notebook | mesmas quantidades e alertas; diferença < 0,02 no estoque de segurança |

## 7. Teste de uso guiado (Requisito 7)

Roteiro executado sobre a versão quase final, combinando os testes automatizados de
fluxo com a inspeção das telas em execução, com o resultado observado:

| Passo | Resultado |
|---|---|
| Abrir o dashboard analítico | Página Panorama carrega com filtros de categoria, loja e período |
| Trocar para a página Reposição | Página carrega com prazo, revisão e nível de serviço ajustáveis |
| Ajustar parâmetros e conferir a recomendação | Quantidade sugerida, alerta e custo recalculam sem erro |
| Abrir a aplicação web | Tela de acesso com abas Entrar e Criar conta |
| Criar conta e entrar | Conta criada e autenticada; senha guardada como hash PBKDF2 com sal |
| Importar planilha de exemplo | 200 linhas importadas; erros de formato recebem mensagem clara |
| Gerar previsão de um produto | Previsão de 7 dias e comparação de métodos disponíveis |
| Calcular reposição | Estoque, cobertura, necessidade, sugestão e custo exibidos |
| Exportar resultado | CSV e Parquet gerados preservando colunas |
| Repetir a importação do mesmo arquivo | Detectada como duplicada, sem duplicar linhas |

## 8. Evidências visuais

As capturas abaixo foram geradas a partir da aplicação em execução
(`docs/img/`).

### Panorama da demanda e das vendas

![Panorama do dashboard](img/dashboard_panorama.png)

### Reposição de estoque

![Página de reposição](img/dashboard_reposicao.png)

### Acesso à aplicação web

![Tela de acesso do app web](img/web_login.png)

## 9. O que foi validado e o que ainda será refinado

**Validado nesta sprint**

- Regras de negócio de conta, importação, previsão e reposição.
- Integridade dos números da camada Gold e aderência ao notebook de reposição.
- Abertura das interfaces sem exceção, incluindo as páginas do dashboard.
- Mensagens de erro para entradas inválidas.
- Isolamento de dados entre usuários e exclusão em cascata.
- Exportação em CSV e Parquet.

**A refinar até a entrega final (Sprint 10)**

- Revisão final de textos e da identidade visual das telas.
- Peça narrativa e pitch (Requisito 8), com curadoria dos gráficos.
- Publicação no Streamlit Community Cloud e link público.
- Síntese final dos insights e fechamento da documentação (Requisito 9).
- Ampliar a captura de telas para os fluxos de importação e previsão.

## 10. Riscos e limitações conhecidos

- A página de reposição usa a regra simplificada do dashboard; o algoritmo
  probabilístico com σ e ρ está no notebook `03_reposicao.ipynb`.
- O dashboard analítico lê a camada Gold estática; ele não importa planilhas novas.
- O app web limita a importação a 25 MB e 100.000 linhas.
- O alerta de ruptura é uma regra de negócio, não um classificador treinado.
- O banco SQLite é adequado à demonstração acadêmica, não a produção multiusuário.

## 11. Rastreabilidade com os requisitos

| Requisito | Evidência nesta sprint |
|---|---|
| 3. EDA | `notebooks/02_eda.ipynb` e contratos de dados em `tests/test_dados_gold.py` |
| 4. Dashboard inicial | Páginas Panorama e Reposição + capturas |
| 5. Proposta de integração e publicação | `docs/planejamento.md` (Streamlit Community Cloud) |
| 6. Dashboard consolidado | Dados Gold carregados de ponta a ponta + `tests/test_dashboard.py` |
| 7. Versão quase final | Este relatório, correções e roteiro de uso |
| 9. Documentação final | Relatório, capturas e índice de documentação no README |
| Bônus — modelagem preditiva | Estudo em `experiments/sprint4_previsao/` |
