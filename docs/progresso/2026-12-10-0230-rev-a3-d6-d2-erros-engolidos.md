## 10/12/2026 — Revisão A3+D6+D2: erros engolidos na grelha, na mola da laje, na reserva do DXF e nos textos de laje

Lote 1 da revisão do código (itens A3, D6, D2), aprovado pelo Eng. Rodrigo em 10/12 04h13 UTC.

- `estructo/falhas_esperadas.py` (novo): `registrar(log, onde, erro, esperados)`. O item continua pulado como antes
  (nada muda no resultado nem no desenho); o erro esperado do ponto fica em DEBUG e qualquer outro tipo (provável erro
  de programação) vai ao registro como WARNING com o rastro, uma vez por ponto e tipo (sem console, o stderr vai a
  `registro/saida-do-programa.log`).
- A3 `analitico/grelha.resolver_grelha_completa`: esperado = mecanismo/bloqueio (o pórtico refaz e o erro sobe lá).
  `analitico/mola_laje._calcular`: esperado = grelha sem apoio (o pórtico já avisa K2-MOLA-LAJE).
- D6 `tqs/reserva_dxf`: entidade do DXF que o ezdxf não copia ou não transforma é contada; a reserva do elemento
  ganha a pendência «N entidades do desenho do TQS não foram lidas (2 HATCH, 1 MTEXT)».
- D2 `aplicacoes/laje_desenho`: os 7 pontos da colocação de textos que pulam uma opção passam por `_recusada`.

Teste: `tests/test_erros_engolidos_a3_d6_d2.py` (6 casos). Os 44 arquivos de teste que usam esses módulos (não
lentos) passam.

Pendências: as outras ~60 capturas genéricas sem registro (relatório, «Erros engolidos, visão geral») protegem a tela
e ficaram como estão.
