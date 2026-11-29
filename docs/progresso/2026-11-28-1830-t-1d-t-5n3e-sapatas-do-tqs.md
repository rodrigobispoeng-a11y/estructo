## 28/11/2026 18h30 UTC — T.1d e T.5N3e: sapatas do TQS (geometria e armadura)

- Pedido do Eng. Rodrigo (28/11): frente «Importar edifício detalhado do TQS». Primeira fatia: as sapatas, que o
  «Importar do TQS» ainda não trazia (caíam no leitor de blocos e eram recusadas como «fora do catálogo»).
- `importar_ldf._sapatas`: elemento `FUNDACAO` com o 1º número 0 vira `Sapata` (base, altura, h0, folga = colar,
  ângulo, DFS, pilares que nascem nela; associada com mais de um pilar). `_blocos` ignora as sapatas.
- `tqs/armadura_sapatas.py`: mapa pelo NOMSAPF.DAT (`armadura_blocos.mapa_por_nomes`, comum aos dois), leitura pelo
  `dwg_ferros`, malhas de baixo, camada de baixo e cobrimento do desenho; `aplicar` põe no detalhe os números, retas e
  pernas do TQS. `Sapata.armadura_tqs` e `SapataDados.tqs` (gravados no projeto e nos dados do detalhe). Trava
  «importado do TQS» no editor da sapata (`tqs/trava.py`) e «Liberar armadura do TQS» pelo caminho comum.
- Conferência no edifício real Guilherme-Anna (fora do repositório): 27/27 sapatas com as dimensões e as armaduras
  detalhadas da DIMSAP.LST; S1 lado a lado com a prancha 003 do TQS (9 N1 ø10 c/11 C=138; 9 N2 ø10 c/11 C=147).
- Dúvida D-790 (faixa da frente D-790..799).
- Testes: `tests/test_tqs_sapatas.py` (6), mais os de TQS, sapatas e importação (894 passaram).
- Revisor (1ª rodada, reprovado): ferros do desenho fora do arranjo descartados sem aviso, trava ligada com a
  armação do Estructo e o `elif` do dimensionamento preso ao ramo do TQS. Corrigidos, com 4 testes a mais (10).
- Pendências: «Conferir com o Estructo» ainda não inclui as sapatas; colar do pilar circular cotado «50,1» (polígono do círculo); sapata excêntrica, H0x ≠ H0y e malha
  superior sem exemplo do TQS.
