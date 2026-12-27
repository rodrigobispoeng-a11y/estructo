## 26/12/2026 — AS.9h: viga mista ao longo das nervuras do steel deck

**O que mudou**
- A macro do steel deck lança pinos também nas vigas que correm ao longo das chapas: quantidade na linha (0 a 2, padrão 1) e espaçamento (padrão 30 cm).
  O pino vai para a parte plana da onda baixa, ao lado da costura ou do vinco, o mais perto possível do eixo da viga (D-3801).
- Cálculo: Rg e Rp, espaçamentos e largura da nervura paralela, as duas superfícies de cisalhamento da laje e a costura mínima de 0,2 % (D-3800 e D-3803).
- Viga que recebe outras vigas biapoiadas agora pode sair mista: a reação de cada uma na concretagem entra na conta. Na viga ao longo das nervuras, só elas
  travam a mesa (D-3802).
- Central: aviso quando os pinos de uma nervura não cabem na mesa da viga.
- Pranchas: planta dos pinos com as vigas ao longo e a distância do eixo; cortes C e D com a onda no lugar real, o pino e a fixação na viga; viga mista típica
  com a onda cortada. Textos da planta dos pinos fora das linhas.

**Testes:** `tests/test_viga_mista_ao_longo_as9h.py`, com as contas à mão. Mudaram de propósito: a viga que recebe outra (AS.9g) e o lado do corte C (AS.9j).

**Pendências:** ok visual. Fila: AS.9l (contraflecha, viga escorada, viga contínua, vibração).

Capturas: `docs/capturas/AS.9h-*.png`, por `tools/bench/capturar_as9h.py`.
