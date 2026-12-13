## 13/12/2026 — EM.14 Emitir as folhas em paralelo

Pedido do Eng. Rodrigo (13/12, «Pode fazer»), depois do EM.13: as folhas eram emitidas uma por vez.

O que mudou:
- `emitir.emitir(processos=)`: cada folha com vistas (armação, detalhes) vai a um processo de trabalho
  (`ProcessPoolExecutor`, o projeto passado uma vez no início de cada processo, prioridade ociosa como no global),
  que a monta (`dxf_da_folha`) e grava em DXF e PDF. Ficam no processo principal, em paralelo com os de trabalho: a
  folha de planta (o gravador é da tela), o memorial e a folha das perspectivas (imagens na memória deste processo).
  Os arquivos, os avisos e as folhas emitidas saem na ordem da lista, como antes. Com menos de 2 folhas por
  processo, uma por vez.
- A tela passa `_processos_da_emissao()`: o número do global (Configurações › Desempenho, ou o automático),
  limitado pela memória livre / memória deste processo (`processos_trabalho.processos_pela_memoria`,
  `memoria_deste_processo_mb`), porque cada processo leva o projeto inteiro; o número fixo das Configurações vale
  sem olhar a memória, como no global.

Resultado (nuvem, 4 processadores, 3 processos, xvfb):
- OBRA-3, 36 folhas em DXF e PDF: 41 → 21,5 s; os 30 DXF entidade por entidade e os 30 PDF (fora a data e o ID)
  iguais à emissão de um processo.
- OBRA-7, 90 folhas: 171 → 124 s; memória de 2,3 GB para 8,6 GB (cada processo ~2,1 GB). O resto é a planta das
  folhas de fôrmas, no processo principal.

Testes: `tests/test_emitir_paralelo_em14.py` (emissão com 2 processos igual à de 1: nomes, ordem, avisos, revisões,
DXF e PDF; poucas folhas ficam num processo; conta da memória à mão). Conferido também com o início «spawn» (o do
Windows).

Pendências: as plantas das folhas de fôrmas (no processo principal, pelo gravador da tela) são o que sobra na OBRA-7.
