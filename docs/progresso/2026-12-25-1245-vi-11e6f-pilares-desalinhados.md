## 25/12/2026 — VI.11e6f: negativo da laje lisa com pilares desalinhados sem faixas em dobro

**O que mudou**
- Pilares com desvio de até 1/4 da distância entre eles são da mesma fila (D-3023); antes, só até uma malha da grelha. A linha se divide no meio entre os dois e o vão vai até o vizinho.
- O pico e o trecho de momento negativo da faixa procuram também na seção do vizinho desalinhado.
- EST-OP-LAJES-PUN: 13 a 21 % menos aço negativo sobre os pilares; pares de faixas sobrepostas no Piso 1 de 63 para 17, estes só pelas pontas (até 13 cm).
- `tools/bench/capturar_plantas_lajes.py --puncao`.

**Oráculo:** limites e vãos à mão pelas coordenadas dos pilares, e o momento da grelha lido estação por estação contra a resistência das barras
(`tests/test_laje_lisa_pilares_desalinhados_d3023.py`).

**Reprocessar** as lajes lisas maciças com pilares desalinhados e reemitir as plantas negativas.

**Pendências:** conferir com uma planta do TQS de pilares desalinhados.
