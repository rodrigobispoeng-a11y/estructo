## 23/12/2026 — R.9: relatórios de piscinas e de escadas

- Os dois grupos que o processamento já calculava passam a ter página na janela de Relatórios, no relatório completo em PDF e na
  conferência do engenheiro.
- Piscina: tensão no solo, flutuação, flexão e fissuras por face, cortante por direção e, na elevada, as reações nos apoios.
- Escada: armaduras com As,nec e As,ef, cortante e flecha da lisa; a viga da espinha de peixe e do balanço. Os outros tipos saem «Sem
  dimensionamento».
- O detalhe editado ou verificado, que o global preserva, é conferido com as barras dele: d, As, VRd1 e flecha refeitos, espaçamento e
  bitola máximos (NBR 6118:2023, 20.1).
- O memorial do grupo sai dos detalhes gravados. O elemento recusado sai NÃO ATENDE com o motivo e o sem detalhe, NÃO VERIFICADO.
- Topo da escada lisa sem barra em cima (rotina do escritório, D-891): engastado reprova; apoiado fica «OK com avisos» na página e
  NÃO VERIFICADO no memorial.

Teste: `test_relatorios_piscinas_escadas_r9.py`, com contas à mão. Capturas: `docs/capturas/R.9-piscinas.png` e `R.9-escadas.png`.

Revisor: duas rodadas, os achados corrigidos com teste (topo engastado, recusado fora do memorial, barras ajustadas, viga fora do arranjo,
critério do detalhe preservado).

Pendência: no topo engastado sem patamar superior o detalhe continua sem a barra de cima; hoje o relatório reprova.
