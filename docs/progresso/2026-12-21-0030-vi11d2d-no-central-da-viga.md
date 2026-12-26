## 21/12/2026 — VI.11d2d: nó central da viga no pilar e pé do pilar que nasce em laje, como o superelemento do TQS

- D-2406: critério `portico_vi_no_central_da_viga` (padrão 1). No Modelo VI, a viga em que chega a face da laje da
  D-2405 ganha nó no centro do pilar (como o 1503 da V5 no FOR0006MSE.GRE do TQS V26): as barras dela saem desse nó sem
  a mola P1 e a P1 vira uma barra do nó ao pilar; a face e os outros RIGID ao mesmo apoio vão a ele. EST-OP-TRANS-5 na
  nuvem: V5 da Cobertura no P8 130 → 53 kN (TQS 58).
- D-2407: critério `portico_vi_nasce_laje_no_mais_perto` (padrão 1): pé do pilar que nasce em laje sem malha pela
  seção liga só ao nó de laje mais perto (RIGID 5766 do P18 do Ático no TQS); P18 |M| do pé 12,5 → 9,6 (TQS 9,3).
- `estructo.tqs.rsx_grelha`: no .GRE de 6 graus a seção da barra é a 5.ª coluna (o leitor lia a 6.ª).
- Roteiro `tools/bench/portico_estructo_regiao.py`: as barras do pórtico do Estructo numa região, par do
  `portico_tqs_regiao.py`.
- Testes: `tests/test_grelha_laje_alem_do_eixo_ate_pilar_d2405.py` (nó central), `tests/test_modelo_vi_montagem.py`
  (D-2407), `tests/test_tqs_rsx_grelha.py`.
- Pendente (VI.11d2e): placar TRANS-5 e TRANS-16 no notebook com este código; V7 do Piso 2 no P8; R mín da Transição;
  mínima da V5 no P8 (29 × 45,5 kN).
- Nota da nuvem: a memória do global em `~/.cache/estructo/memoria-global` guardou um pórtico de uma rodada com erro
  de código e o devolveu nas rodadas seguintes (sem lajes); apagar a pasta ao trocar o código entre rodadas.
