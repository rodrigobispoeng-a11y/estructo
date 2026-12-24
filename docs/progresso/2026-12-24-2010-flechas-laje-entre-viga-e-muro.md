## 24/12/2026 — Flechas da grelha: laje entre viga e muro não é balanço

Auditoria linha a linha (pedido do Eng. Rodrigo de 24/12/2026), `estructo/analitico/flechas_grelha.py`.

- **Erro 1, contra a segurança:** a verificação de flecha só olhava os lados da laje apoiados em viga. A laje com viga num
  lado e muro (ou pilares) no lado oposto era tomada como balanço e o limite da Tabela 13.3 da NBR 6118 dobrava. À mão:
  laje de 1,50 m de vão, limite 6 mm; saía 12 mm. Agora, apoio em muro ou pilar a mais de meia largura dos lados
  apoiados em viga tira a laje do caso de balanço.
- **Erro 2:** no pavimento repetido, o contorno da laje era sempre o da planta, sem a exceção da ocorrência: o vão, o limite
  e o campo desenhado saíam os do andar padrão.
- D-724 atualizada. Testes: `tests/test_flechas_grelha.py` (dois novos, que falham sem a correção).
- Esforços, armaduras e placares contra o TQS não mudam: só o limite e a figura da verificação de flecha.
- **Conferir de novo:** flechas de lajes entre viga e muro, e de lajes com contorno diferente num andar do tipo.
