## 15/11/2026 — Detalhe de pilares no modelo DET-PILARES (lance isolado e prumada inteira)

Pedido do Eng. Rodrigo (15/11/2026 14h41–14h56 Cuiabá): o detalhamento final de pilares segue estritamente o DXF modelo
(camadas, cores, estribo, cota da faixa, quebra de texto, hachuras, alturas de texto, símbolos), com os dois modelos como
critério, seção com a maior dimensão na horizontal, estribo abaixo ou ao lado, escalas 1:25 e 1:35 configuráveis, sem
espaços vazios e sem sobreposições.

O que mudou:
- `estructo/aplicacoes/pilar_detalhe.py` (novo): o gerador dos dois modelos e o conferidor `sobreposicoes`.
- `ferro_desenho`: `Ferro.arcos` (arco só em vértices escolhidos) e o formato "tqs" da faixa (linha com 1,8 mm além e
  círculos duplos).
- `saida_folha`: hachura em SOLID, «ø» → «%%c», linha ESTILO_TQS_0002 para a seção de cima, camada FERROLONG para o que
  está na seção.
- Critérios novos: `pilares_modelo_detalhamento`, `pilares_posicao_estribo`, `pilares_escala_secao`,
  `pilares_escala_elevacao` (testes de contagem de critérios atualizados: regra nova, não ajuste de oráculo).
- `pilares_do_modelo.documentos` usa o gerador novo (o «nX» vai no título); `tools/exemplo_3d.py` passa as opções.
- Regras medidas em `docs/desenho/MODELO-DETALHE-PILARES.md`; dúvidas em D-357.
- Testes: `tests/test_pilar_detalhe_modelo.py` (medidas do modelo como oráculo; nenhuma sobreposição em todos os
  pilares do edifício-modelo, nos dois modelos e nas duas posições do estribo).

Pendências: fase 2 (L, U, circular, engarrafamento, estribos dentro da fundação); a armação dimensionada do
edifício-modelo depende do tempo do `pm.dimensionar` (frente Pilares).

Divisão da prumada: a 1:35 a prumada inteira de 8 ou 9 lances passa da altura útil da A1 (57,4 cm); ela se divide em
trechos de lances consecutivos, o maior que cabe em cada um («P6=P7 Lances 1 - 6», «P6=P7 Lances 7 - 9»), como os
títulos do modelo. `tests/test_exemplo_3d.py` passa a esperar esses nomes (regra nova, não ajuste de oráculo).
