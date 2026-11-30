## 30/11/2026 — S.3c3 Mesa colaborante da viga ao lado de nervurada e treliçada (D-1056)

Item: S.3c3 (Cobertura nervurada do Mod-Padrão; rodada da ponte no TQS V26).

O que mudou:
- Critério `portico_mesa_capa_nervurada` (padrão 1). `analitico/portico.abas`: laje nervurada ou treliçada ao lado dá mesa com a espessura da capa (antes: sem mesa, aviso
  K2-MESA-TIPO). A grelha usa a mesma mesa (K.3d7a).
- Oráculos antigos da nervurada (armadura 3D, fatia, estribos) com o critério em 0 (fixture `vigas_sem_mesa_na_nervurada`),
  sem mudar o oráculo.
- Teste: `tests/test_mesa_nervurada_d1056.py` (seção T à mão: 0,50 × 0,04 numa viga 15 × 50, A e Iy; treliçada; sem
  capa fica sem mesa).
- R3 refeita (Cobertura): Mk+ 0,62 → 0,78 em soma, mediana 1,11; Tipo sem mudança. Números em privado/.

Pendências: o divisor do maciço da nervurada junto às vigas (TQS 1,6 e 6) piorou a R3 e não entrou (D-1056); V5/V7 e
V1/V4 da Cobertura no 1º vão ficam para a comparação por barra.
