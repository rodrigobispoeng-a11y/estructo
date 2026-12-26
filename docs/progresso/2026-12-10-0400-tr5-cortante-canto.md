## 10/12/2026 — TR.5: cortante no canto reentrante da treliçada (D-1450)

- OBRA-3 R02 Cobertura L309 recusada no cortante (V 23,5 > VRd1 15,7 kN na vigota y = −2,36). A grelha do TQS da R02
  não tem pico ali (0,574 tf característico na ponta, como as vizinhas).
- Causa: travamento falso (VI.10b9) na folga sobre a viga do degrau, criado pelo bloco de canto juntado à coluna do
  retângulo vizinho; virava um toco da quina das vigas até a vigota.
- `trelicada.travamentos_dos_enchimentos(..., contorno=)` e `_fora_da_borda`: a faixa por dentro da qual passa um lado
  do contorno paralelo a ela deixa de ser travamento nesse trecho; `grelha` passa o contorno da laje.
- L309 passa: V/VRd1 1,50 → 0,60. Conferência com os .GRE do TQS em 6 obras na D-1450.
- Teste novo: `tests/test_trelicada_travamento_borda_tr5.py` (casos à mão).
- Pendências: outras treliçadas com V > VRd1 nas obras (OBRA-10 Cobertura L305 1,62; OBRA-13 Superior L105 1,23;
  OBRA-12 Cobertura L204 1,02) para a TR.5b, conferir contra o .GRE do TQS.
