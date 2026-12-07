## 07/12/2026 — VI.10d3b (G1) Ponta de viga dentro de um pilar com outro justaposto

- Item: VI.10d3b, grelha G1 da OBRA-4 (03-TIPO_01, K3-NO-SOLTO no P962). D-1263.
- O que mudou: `estructo/analitico/grelha.py` (`zonas_nos_pilares`): a ponta dentro de um pilar não ganha o apoio
  de «face encostada» no pilar vizinho. Teste `tests/test_grelha_pilares_justapostos_vi10d3b.py` (falha antes, passa
  depois; geometria à mão). Testes de grelha e de vigas passando.
- Na OBRA-4: a grelha do 03-TIPO_01 monta sem erro.
- Pendências: G2 (01-TERREO: V40 e V41 não importadas, eixo com «ARD/ARE ENG 0.50»), G4 (molas do ROOFTOP e da RESERVA).
