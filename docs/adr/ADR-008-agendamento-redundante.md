# ADR-008 · Agendamento redundante (duas janelas)

**Status:** aceito · **Data:** 14/11/2026

**Contexto.** O workflow foi programado para 21:30 UTC (18:30 em Brasília). Na aba Actions, as execuções agendadas de 12/11 e 13/11 começaram às 23:01 e 22:37 (horário de Brasília), ou seja, com cerca de 4h30 de atraso. O preço do TCGplayer só existe no dia e o bruto é imutável: se a execução atrasar a ponto de cruzar a meia-noite de Brasília, `hoje_brt()` passa a ser o dia seguinte, a trava de frescor aborta (nada é gravado) e o dia anterior vira lacuna permanente.

**Decisão.** Duas janelas de agendamento: 20:45 UTC (17:45 BRT, logo após a atualização do TCGCSV, por volta de 17h05 BRT) e 22:00 UTC (19:00 BRT, reserva). Como a coleta é idempotente, a segunda execução não grava nada quando a primeira deu certo; o grupo de `concurrency` impede execuções simultâneas.

**Consequências.** (+) Tolera atrasos e uma falha isolada. (−) Em dias de atraso longo, uma das execuções pode terminar em vermelho pela trava de frescor, sem prejuízo para os dados. O GitHub também pode pular execuções agendadas em horários de pico: acompanhar a aba Actions e declarar no README qualquer dia sem coleta.

## Revisão 1 (18/11/2026)

**Fato observado.** As janelas de 20:45 e 22:00 UTC não foram suficientes. Em 16/11 as duas execuções agendadas só começaram às 00:09 e 01:15 de 17/11 (BRT), ou seja, com atraso de 6h a 6h30. Já com `hoje_brt()` no dia seguinte, a trava de frescor abortou as duas (nada foi gravado), e **16/11/2026 virou lacuna permanente** no lake. Em 17/11 a primeira execução rodou às 23:35 e coletou; a seguinte (00:14 de 18/11) abortou pela mesma trava, sem prejuízo.

**Decisão.** Seis janelas, de 20:10 a 22:10 UTC (17:10 a 19:10 BRT), com a primeira logo depois da publicação do TCGCSV. Como o atraso do GitHub é independente por execução, mais janelas aumentam a chance de uma cair antes da meia-noite. A coleta continua idempotente e o `concurrency` evita execuções simultâneas. Como reserva final, o aluno pode disparar o workflow manualmente (Run workflow, sem `allow_stale`) a partir das 17h05 BRT.

**Consequências.** (+) Maior tolerância a atrasos do agendador. (−) Mais execuções vermelhas "por segurança" quando o dia já foi coletado e a execução atrasada passa da meia-noite; elas não alteram dados. Não existe recuperação do preço de um dia perdido: a lacuna é declarada no README.

## Revisão 2 (27/11/2026)

**Fato observado.** Mesmo com seis janelas, o agendador do GitHub chegou a atrasar as execuções em 7 horas ou mais: em 25/11, cinco execuções agendadas rodaram entre 00:35 e 01:51 (BRT). Passada a meia-noite, `hoje_brt()` virava o dia seguinte e a trava de frescor abortava todas. Novas lacunas permanentes: 20/11 (servidor do lake fora do ar), 23/11 e 24/11.

**Diagnóstico.** O defeito estava na regra de data, não só no agendador. O TCGCSV publica **uma vez por dia (~17h05 BRT)** e esse preço continua valendo até a publicação seguinte. Uma execução às 00:35 vê o preço de ontem, que é o preço correto *de ontem*. Rejeitá-lo era seguro, mas jogava fora um dado legítimo.

**Decisão.** O dia de referência passa a ser a **data do carimbo `last-updated.txt` do TCGCSV (BRT)**, e não a data em que a execução começou (`dia_de_referencia` em `collect.py`):
- carimbo do próprio dia da execução: grava na chave de hoje (comportamento anterior);
- carimbo do dia anterior (execução tardia ou antecipada): grava na chave **do dia do carimbo**, nunca na de hoje; se o dia já existe, nada é gravado e a execução termina com sucesso;
- carimbo com mais de um dia de atraso: aborta (`DadoDefasadoError`, exit 2), pois o TCGCSV parou.

O bruto continua imutável (`put_if_absent`), a chave sempre diz o dia em que o preço realmente foi publicado, e `--allow-stale` segue disponível apenas por conta e risco. Os testes cobrem execução tardia, execução no próprio dia, execução antecipada com o dia já coletado e TCGCSV parado.

**Consequências.** (+) Um dia só se perde se **nenhuma** execução (agendada ou manual) rodar entre 17h05 de um dia e 17h05 do seguinte, uma janela de 24 horas em vez de ~7 horas. Execuções tardias passam a terminar em verde. (−) O valor da coleta de um dia pode ser gravado até ~24 h depois da publicação; o `chave_raw` e a data da chave continuam identificando o dia de origem. Lacunas anteriores (12, 13, 16, 20, 23 e 24/11) são permanentes: o TCGCSV não serve histórico.
