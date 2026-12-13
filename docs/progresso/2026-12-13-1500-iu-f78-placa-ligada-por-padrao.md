## 13/12/2026 — IU.F78 (M1c): planta pela placa de vídeo ligada por padrão

**Decisão:** Eng. Rodrigo, cartão «Ligar a planta pela placa de vídeo por padrão no modelador?» → «Ligar por padrão»
(13/12/2026 14h52 UTC), depois das capturas lado a lado da IU.F77 (Qt × placa: fundo, grade, «!», tracejado e textos
iguais; 1–2 % de pixels diferentes de antisserrilhado) e das medidas no notebook (quadro RTX 120–160 → 8–9 ms, Intel
UHD 93–128 → 18–25 ms).

**O que mudou:** `placa.ligada()` liga sem a variável; `ESTRUCTO_PLANTA_PLACA=0` desliga. Sem OpenGL 3.3
(`placa.disponivel`: área de trabalho remota, máquina virtual, driver antigo) a planta fica com o desenho do Qt.
`tests/conftest.py` põe `ESTRUCTO_PLANTA_PLACA=0` (os testes da placa ligam por conta própria).

**Pendências:** atualizar a cena na placa depois do comando ainda custa 40–65 ms (OBRA-7).
