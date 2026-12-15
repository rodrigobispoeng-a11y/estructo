## 15/12/2026 — RR.3 e RR.5: perfil da obra do Ronaldo e colisão cabo × passiva da Central

RR.3 (nuvem, 4 processadores, núcleo Rust, memória dos lances vazia; `tools/bench/global_gd.py`, com cProfile no
processo principal): global 332 s, Gerar detalhamento 144 s (2º Gerar 17 s).
- Global: 182 s depois da execução, no `_aplicar_global`; 153 s na colisão cabo × passiva da Central
  (`colisao_passiva.avisos_de_colisao`), chamada 3 vezes (`atualizar_central` e os `montar_central` de pilares e
  brocas). Ela media todos os pares passiva × passiva (86 mil cápsulas) e os descartava.
- Gerar: render das 4 perspectivas 114 s, textos das lajes 28 s, protensão 19 s.

RR.5: `indice.pares_entre` (cápsulas de um lado contra as do outro, em blocos, numpy; a mesma comparação de caixas)
e `interpenetracoes(so_entre=)`; `montar_central(modelo=False)` no fim do global para pilares e brocas (as alturas
de bloco D-428 que mudam o modelo mantêm a Central refeita). Testes `tests/test_rr5_colisao_so_entre.py` (força bruta
como oráculo do índice; lista inteira filtrada = `so_entre`). Avisos da obra iguais (81), colisão 17,3 → 4,6 s por
chamada (`tools/bench/colisao_central.py`). Global sem perfilador: main 167,9 s → 114,4 s.

Pendências: RR.6 a RR.9 (`docs/roadmap/35-rr.md`).
