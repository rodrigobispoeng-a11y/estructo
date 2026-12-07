## 07/12/2026 — VI.10d3c ROOFTOP e RESERVA da OBRA-4 nas reações

- Item: VI.10d3c (OBRA-4, grelhas G3 e G4). D-1265, D-1266.
- O que mudou (`estructo/tqs/importar_ldf.py`):
  - lance retangular girado 90° ou 270° em relação ao primeiro troca b e h, sem aviso (P20: «R 25/100 ANG 90»
    embaixo, «R 100/19» em cima; D-1265);
  - seção retangular que muda de tamanho com um canto fixo em todos os lances importa com a inserção nesse canto
    (`Pilar.insercao` Canto 1 a 4; P12: 180/30 → 150/25 → 80/25 com o canto de x e y mínimos fixo; D-1266). Antes
    ficava centrada no primeiro lance, 15 cm fora em x: a V609 do ROOFTOP terminava fora do P12.
- Testes: `test_importar_ldf.py::test_parede_girada_90_entre_lances_troca_b_e_h`,
  `::test_secao_que_diminui_com_canto_fixo_vira_insercao_no_canto` (contornos à mão em cm no docstring) e o caso de
  90° de `test_avisos_de_angulo_posicao_e_planta_faltando`; 2663 testes de importação/ponte TQS verdes.
- Falso «resíduo alto» do 06-TIPO: só com a P20 corrigida, 4 repetições caíam por resíduo; com o P12 no lugar, as
  13 repetições resolvem com resíduo relativo máximo 2,3e-8 (limite 1e-6; escalado por Jacobi 1e-11). Era sintoma do
  P12 deslocado, não ruído: `nucleo.RESIDUO_RELATIVO` mantido, sem dúvida nova de critério.
- OBRA-4 (equilíbrio só do pórtico, nuvem): nenhuma grelha fora; ΣFZ 115 548 × 120 237 kN (96,1 %; antes 95,9 %);
  PP 96,4 %, permanentes 98,0 % (antes 98,7 %), acidentais 85,3 % (antes 83,2 %).
- Pendências: a queda de 350 kN nas permanentes com o ROOFTOP/RESERVA entrando (a conferir na próxima rodada completa);
  VI.10d7 (lentidão da uniformização de pilares-parede).
