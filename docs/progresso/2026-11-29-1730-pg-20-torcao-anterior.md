## 29/11/2026 — PG.20: voltas da torção do pilar começam pelo arranjo da volta anterior

Decisão do Eng. Rodrigo (29/11/2026, cartão «Nas voltas da torção do pilar, começar a busca pelo arranjo da volta
anterior?»: «Sim, começar do anterior»).

O que mudou:
- `arranjos.menor_arranjo(..., anterior=)`: os arranjos do catálogo mais leves que o escolhido na volta anterior não
  são testados de novo; entram em `recusados` com o motivo daquela volta. Nas voltas da torção a armadura longitudinal
  descontada para a torção só cresce, então esses arranjos continuariam recusados.
- `calculadora.dimensionar_lance`: o laço da torção passa a escolha da volta anterior.
- Teste `tests/test_pilar_torcao_anterior_pg20.py`: oráculo = busca completa em cada volta (mesmo arranjo, mesmas
  seções verificadas, mesmos recusados).

Conferência (nuvem, ESBELTO-15, 2 processos, mesmo contêiner, antes e depois):
- pilares 2230 → 1412 s (global 2521 → 1684 s);
- arranjo, estribo, As e número de recusados iguais nos 90 lances (69 com arranjo, 21 sem arranjo nos dois).

Pendências: ESBELTO-15 ainda gasta cerca de 25 min depois do último lance (provável uniformização entre lances).
