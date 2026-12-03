# ATAM — validação da arquitetura

> Rascunho com o raciocínio arquitetural. As seções marcadas **[preencher]** dependem da série real: complete-as antes da entrega.

## Atributos de qualidade e cenários

| ID | Atributo | Cenário | Resposta da arquitetura | Evidência |
|---|---|---|---|---|
| Q1 | Integridade | Coleta roda duas vezes no mesmo dia | Segunda execução não chama a API nem grava | `test_idempotencia_...` |
| Q2 | Integridade | TCGCSV ainda não publicou o dia | Coleta aborta (exit 2); nada é gravado na chave de hoje | `test_dado_defasado_...` |
| Q3 | Auditabilidade | Verificar um valor em reais | `market_price_brl`, cotação e `data_ptax` no fato; `chave_raw` na silver | `test_gold_ptax.py` |
| Q4 | Recuperabilidade | Silver/gold corrompidos | `rebuild` reconstrói tudo do bruto | `test_silver_e_reconstruivel_do_bruto` |
| Q5 | Interoperabilidade | Colega grava um tipo diferente | `TRY_CAST` no staging + `union_by_name` | `gold.py` |
| Q6 | Correção financeira | Fim de semana/feriado sem PTAX | `ASOF JOIN`, nunca cotação futura | `test_nunca_usa_cotacao_posterior` |
| Q7 | Correção financeira | Futuro vazando na carteira | Composição só com o 1º dia | `test_composicao_nao_usa_informacao_do_futuro` |
| Q8 | Disponibilidade | Agendador do GitHub atrasa horas | Duas janelas e coleta idempotente (ADR-008) | Aba Actions: execuções concluídas em 12/11 a 15/11, 17 a 19/11, 21 e 22/11; falhas reais em 16, 20, 23 e 24/11 (ADR-008, revisões 1 e 2) |

## Pontos de sensibilidade

- **Taxa de venda (15%).** Muda o resultado das carteiras de cartas e selado, mas não o do dólar nem do CDI. O dashboard mostra o retorno com e sem taxa e a diferença. **[preencher: diferença observada, por carteira]**
- **Spread PTAX compra/venda.** Entra no `dolar` e nas carteiras de cartas: em período curto pesa proporcionalmente mais.
- **Janela comum (P3/P5).** Uma coleção de lançamento recente encurta a janela de todas.
- **Heurísticas de classificação** (`tipo_produto`, `categoria_selado`, "Double Rare em diante"): alteram os índices da P2 e a escolha do selado.

## Trade-offs

| Decisão | Ganho | Custo |
|---|---|---|
| Bruto imutável + guarda de frescor | Nunca grava preço defasado como atual | Exige rodar depois das 17h BRT; um dia perdido é permanente |
| Reconstruir silver/gold inteiros a cada dia | Simples, determinístico, sem estado | Custo cresce com o histórico (irrelevante em ~7 semanas) |
| Estrela sobre silver de todos | Perguntas da turma sem ETL extra | Depende de os colegas respeitarem o contrato |
| Último preço conhecido na carteira | Evita buracos | Pode mascarar iliquidez (por isso o dia é marcado) |

## Riscos

| ID | Risco | Mitigação |
|---|---|---|
| R1 | Dia sem coleta | Lacuna declarada no README; nada é inventado |
| R2 | Formato real da fonte diverge dos parsers | Quarentena + log; validar na primeira coleta real |
| R3 | `market_price` nulo para produtos ilíquidos | Nulo preservado; fora de médias/variações |
| R4 | Série curta (~7 semanas) | Linguagem descritiva, sem previsão |
| R5 | Cartas caras compram 0 unidades na `cesta_raras` | Documentado no ADR-006 |
| R6 | Atraso do agendador empurra a coleta para depois da meia-noite | **Materializado em 16, 23 e 24/11/2026** (atrasos de 6 h a 7 h+). ADR-008, revisão 1 (seis janelas) e revisão 2 (dia de referência = data do carimbo do TCGCSV; janela de recuperação de 24 h). A trava de frescor continua impedindo gravar preço no dia errado |
| R7 | Troca de infraestrutura da turma (endpoint e credenciais do lake) durante a coleta | Configuração só por variáveis/secrets, sem endpoint fixo no código; lacuna declarada no README |
| R8 | Servidor do lake indisponível (TLS) em 20/11/2026 | A coleta falhou sem gravar nada; dia 20/11 perdido; lacuna declarada. A revisão 2 do ADR-008 reduz o risco de repetição | 

## Resultados observados

**Já verificado (dados reais, 12/11 a 14/11/2026)**

- **Coleção e série.** ASC (group_id 24541). Primeira coleta em 12/11/2026. Execuções agendadas de 12/11 e 13/11 concluídas com sucesso (aba Actions). A execução agendada de 11/11 falhou, provavelmente porque os secrets ainda não estavam configurados (inferência: o log não foi analisado); a coleta da ASC só começou em 12/11. **Lacuna (14/11/2026):** o professor trocou o endpoint do RustFS e revogou as credenciais antigas; os brutos de 12/11 e 13/11 ficaram no servidor antigo e não foram migrados. Após atualizar os secrets (`S3_ENDPOINT_URL`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`), a execução manual de 14/11 gravou raw, silver, gold e `gold_turma` da ASC no lake novo. A série passa a começar em 14/11/2026 e a lacuna de dois dias é permanente (ADR-002).
- **Qualidade.** Primeira carga da ASC: 620 produtos, 658 linhas de preço, **0 registros na quarentena**; câmbio com 4 dias úteis e CDI com 7 dias.
- **R2 (formato real da fonte).** O parser do TCGCSV leu a resposta real sem ajustes. O parser da PTAX tinha um defeito: o BCB publica `Fechamento PTAX`, não `Fechamento`, e nenhum dia de câmbio entrava. Corrigido (ADR-003, nota) e coberto por teste.
- **Heurísticas de classificação (validadas em 14/11).** Raridades reais conferidas (ADR-004, nota). Defeito encontrado e corrigido: as 5 Code Cards da ASC eram classificadas como selado e distorceriam a pergunta 2 e a escolha do selado; coberto por testes.
- **Idempotência.** Segunda execução no mesmo dia: 0 objetos gravados em todas as fontes, com silver e gold idênticas.
- **Carteira no primeiro dia (ASC).** `cesta_raras` terminou 100% em caixa (nenhuma das dez cartas mais caras cabe em R$ 100), com retorno 0,0%. `selado` e `propria`, após a revisão 1 do ADR-006, investem parte do capital; seu retorno do primeiro dia (−13,5% e −11,8%) reflete apenas a taxa de venda de 15% aplicada sobre a parte investida na liquidação, não variação de preço.
- **Agendamento.** As execuções agendadas começaram com cerca de 4h30 de atraso (23:01 e 22:37 BRT para um cron de 18:30 BRT), o que motivou o ADR-008.
- **Série curta.** Cerca de quatro semanas de coleta até a entrega: descreve o período, não sustenta previsão.

## Resultados finais (coleção ASC, série de 14/11 a 01/12/2026)

> Leitura descritiva do período observado, não previsão nem recomendação de compra. A série é curta (cerca de duas semanas e meia), então nenhuma conclusão vale além desse intervalo.

**Dias coletados e lacunas.** 14 dias de preços da ASC no lake novo. Lacunas declaradas: 12/11 e 13/11 (troca do endpoint e revogação da chave antiga, dados não recuperáveis), 16/11, 23/11 e 24/11 (atrasos do agendador do GitHub Actions que cruzaram a meia-noite) e 20/11 (indisponibilidade TLS do servidor do lake). A causa dos atrasos foi tratada na ADR-008 (revisões 1 e 2): seis janelas de cron e regra do dia de referência, em que a data da chave é a do carimbo do TCGCSV, com janela de recuperação de 24 horas. Desde a correção, as execuções agendadas ficaram verdes.

**P3, coleção que mais valorizou na turma.** A comparação só é justa na janela comum de 27/11 a 30/11, porque as coleções começaram em dias diferentes. DRI e MEG ficaram fora por não cobrirem essa janela. No índice base 100: PBL 104,6; ASC 102,8; MEW 100,2 (último preço em 29/11); PRE 99,0; BLK 98,1. A ASC ficou em segundo lugar na janela.

**P2, selado × cartas na minha coleção.** No orçamento de R$ 1.000, a carteira do selado terminou em R$ 899,54 (-10,05%) e a carteira própria de cartas em R$ 861,02 (-13,90%), ambas líquidas da taxa de venda de 15%. Nesse período, o selado teve desempenho melhor que as cartas da carteira própria.

**P5, cartas com melhor retorno por risco.** Com poucos dias, a volatilidade de várias cartas é muito pequena e a razão retorno/risco fica instável. O ranking foi lido como indicativo e restrito à janela comum.

**Placar da carteira.** Na turma (6 coleções com carteira): o selado ganhou do CDI em 1 de 6 (MEW, +2,42%); a cesta das 10 mais caras ganhou do dólar parado em 4 de 6; a menor perda máxima foi da DRI (-4,6%). Na ASC: selado -10,05% (excesso sobre o CDI de -10,56%, perda máxima -6,21%); cesta +0,51%, igual ao CDI porque ficou 100% em caixa; carteira própria -13,90% (excesso de -14,41%, perda máxima -5,76%); dólar parado -1,5%; CDI +0,5%.

**Diferença com e sem taxa de venda.** A taxa de 15% domina o resultado das carteiras de selado e de cartas próprias: o dashboard mostra a tabela de sensibilidade, e sem a taxa a perda do selado desaparece quase por completo. A cesta e o CDI não são afetados, pois não houve venda.

**Limitações encontradas na prática.**
- Série curta, com seis dias perdidos, o que enfraquece qualquer comparação de risco.
- Janela comum da P3 de apenas quatro dias, com DRI e MEG excluídas; a MEW sem preço em 30/11.
- A cesta das 10 mais caras ficou 100% em caixa na ASC, pois nenhuma dessas cartas cabe em R$ 100 por posição; por isso ela é igual ao CDI.
- O selado comprado foi uma Premium Collection, porque a booster box excede o orçamento de R$ 1.000.
- Na P5, o requisito de imagem ao passar o mouse foi atendido como miniaturas na tabela.
- Dependência de infraestrutura de terceiros (TCGCSV, lake da turma, agendador do GitHub), registrada nos riscos R6 a R8.
