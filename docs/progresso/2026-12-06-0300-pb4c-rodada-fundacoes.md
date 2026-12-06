## 06/12/2026 — PB.4c: correções da rodada PB.4b (fundações na volta do TQS)

Rodada no TQS V26.8.42 (EST-PB4B, notebook, segundo plano, sem caixas de erro nem ERROS.TXT): as 7 mudanças esperadas
voltaram (S1 base e altura, B1 caixa/altura/diâmetro/espaçamento, VA1 h); o B2 triangular acusou 2 diferenças falsas.

O que mudou:
- `estructo/tqs/importar_ldf.py`: o bloco lê do FUNDACAO o embutimento (índice 11) e o comprimento das estacas (índice
  15, cm; antes tido como carga); no formato 1 com SY > 0 o espaçamento é o SY (D-1171).
- `estructo/tqs/atualizar_original.py`: bloco com contorno poligonal do TQS não compara a caixa (aviso); embutimento e
  comprimento das estacas entram na fusão de três vias.
- `tools/tqs_ponte/rodada_pb4b.py`: imprime a linha de números do FUNDACAO (que vem na linha seguinte do LDF).
- Testes: embutimento/comprimento e triangular pelo SY (`test_tqs_blocos_ldf.py`); B2 da rodada sem mudança e com o
  comprimento mudado (`test_tqs_atualizar_fundacoes_pb4b.py`).

Pendências: 11º número do FUNDACAO (distância à face?) a separar numa rodada com face ≠ diâmetro; pasta «Fundacao» sem
acento criada a mais no EST-PB4B; saída própria da montagem fora do log da vigia.
