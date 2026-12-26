## 11/12/2026 — CAL.3 calibração do detalhamento: porta-estribo e vigas de um apoio (D-1736..1738)

- Item: etapa de calibração do detalhamento automático (objetivo de 29/11/2026), fatia CAL.3.
- Mudou: `vigas.armacao._porta_como_reforco` (D-1736, critério `vigas_porta_estribos_como_reforco`): o reforço curto
  que ia até a ponta da viga sobre um porta-estribo de área suficiente vira o gancho do porta-estribo, que fica
  ancorado naquela ponta (`BarraViga.ancorada_e/_d`, lido pelo `_fracao_porta`). `vigas.armacao._juntar_porta`
  (D-1737, critério `vigas_juntar_porta_estribos`): porta-estribo e negativo longo ou positivo aos apoios iguais
  sobrepostos numa barra só, até 12 m. `vigas.entrada.entrada_da_viga` (D-1738): a viga escolhida no LDF sob um
  pilar que nasce é apoio em todas as vigas (antes só nas protendidas, D-1694).
- Medição (OBRA-2 e OBRA-3 importadas e processadas na nuvem): vigas com armadura do TQS OBRA-2 3 919 → 3 802 kg
  (TQS 3 894), OBRA-3 3 120 → 3 069 kg (TQS 3 081); nenhum aviso novo. V101 da OBRA-2 igual à do TQS (N1 2 ø10, N2
  2 ø10, estribos).
- Teste: `tests/test_porta_estribos_cal3_d1736.py` (viga de um apoio com o gancho e o ℓb à mão; contínua de dois vãos
  com os dois traspasses de ℓb da ø10 de cima à mão; viga apoiada na viga escolhida sob pilar que nasce).
- Pendências: ok visual das capturas lado a lado (V101, V105, V107, V152 da OBRA-2). Os 19 anéis de vigas sem pilar
  no canto seguem com a ponta livre no detalhamento (D-1738).
