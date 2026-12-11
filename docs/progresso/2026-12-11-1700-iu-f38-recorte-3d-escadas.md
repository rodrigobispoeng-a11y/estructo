## 11/12/2026 — IU.F38: recorte 3D das escadas só com o que está perto do lance

Item (b) da fila de fluidez (HANDOFF «Fluidez com obras grandes»). O recorte 3D das escadas na laje com cubetas
(`recorte_malha.subtrair`) passava por todas as faces e peças da laje inteira.

- Tampas: a face do cortador cuja caixa não chega perto da caixa do lance (10 µm de folga) é pulada antes da seção;
  as peças dos outros cortadores entram no corte da tampa só se a caixa delas (com 2·TOL) cruza o plano da face, e só
  quando há tampa (`_pecas_no_plano`).
- Arestas (`_fora`): só as peças cuja caixa toca a do segmento (`_pecas_perto`).
- Caixas das peças em vetor (`_caixas_das_pecas`, mesmas contas de `_caixa_da_peca`, por tolerância).
- Peças do cortador de prisma feitas na primeira leitura (`Cortador.pecas` preguiçoso): a laje que nenhum triângulo
  do lance alcança não é triangulada.
- Resultado idêntico: os prismas da vista 3D de 11 obras (OBRA-1/2/3/7 e as outras do pacote, edifício-modelo) e os
  estados de mover/desfazer pilar e viga da OBRA-7 iguais à main bit a bit.
- OBRA-7 (nuvem): 3D ao carregar 22,3 → 12,5 s (recorte 18,6 → 7,9 s); mover pilar com o 3D 6,3 → 2,9 s (sem o
  IU.F36, que corta as emendas). Sobra a triangulação das lajes que a escada alcança (~5 s, I1 do ranking).
- Teste: `tests/test_recorte_3d_escadas_fluidez_b.py` (oráculo: a conta com todas as faces e peças).
