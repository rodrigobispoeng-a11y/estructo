## 25/12/2026 — VI.10e12 Reforço dos furos das protendidas e planta à parte das lajes estreitas

- L601 da OBRA-7: os seis furos que cortam barras fora do núcleo levam reforço dos dois lados e as faces como borda livre (D-3100). O poço dentro do núcleo P13 não leva: as barras
  acabam na parede dele.
- Térreo da OBRA-7: a planta passa de 1:100 a 1:75, só com a região das lajes, e L202, L204, L205, L206 e L8006 saem em planta à parte em 1:50 (D-3101).
- Os pedaços de uma linha cortada no recorte da planta tinham o mesmo id, o que impedia exportar o DXF; agora cada um tem o seu.
- Revisão independente: seis correções (furo redondo, furo encostado na viga, pilar em L, negativo que passava sobre o furo, planta editada com lajes repetidas,
  conferência das lajes com a planta à parte).
- Testes: `tests/test_passiva_rpus_vi10e9.py` (contas manuais do reforço) e `tests/test_lajes_planta_ampliada_d3101.py`.
- Pendência: VI.10e13 (arrumação mais rápida).
