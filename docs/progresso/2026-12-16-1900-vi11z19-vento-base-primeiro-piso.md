## 16/12/2026 — VI.11z19: vento da meia faixa abaixo do 1º piso no 1º piso, como o TQS (D-2351)

- **Item:** VI.11 obra-padrão × TQS, esforços. Transição V4 no P10 só divergia nos casos de vento.
- **O que mudou:** critério `vento_base_no_primeiro_piso` (padrão sim). `vento.com_vento` soma a força da meia faixa
  da base à do piso mais baixo em vez de pô-la no pé dos pilares; `acoes_horizontais` e a estabilidade leem o critério.
  A fixture `padroes_antes_da_d2240` fixa «não» (regra antiga, D-366).
- **Medida:** FORCAS de vento do .POR do TQS no 1º piso 38,49 kN = 25,67 + 12,84 do Estructo (as 4 direções).
- **Teste:** `tests/test_vento_base_no_primeiro_piso_d2351.py` (1º piso 1,5 F, demais 0,5 F/F, base 0, reação −2 F).
- **Pendências:** placar 50 no PR; `test_placa_mouse_camada` falha igual sem a mudança (janela real, fora do escopo).
