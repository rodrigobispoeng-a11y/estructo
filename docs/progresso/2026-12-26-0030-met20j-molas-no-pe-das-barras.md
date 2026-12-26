## 26/12/2026 — MET.20j: molas da fundação no pé das barras de aço

- Sapata, bloco e tubulão sob a barra «Pilar», o montante e o pilar treliçado entram no pórtico com as molas do solo, quando o critério está ligado (D-3550).
- A janela «Interação solo-estrutura» e o pórtico com a fundação passam a aceitar essas bases: tensões, recalques e esforços nas estacas.
- Com o critério desligado, que é o padrão, nada muda. Fundação só com pilares de concreto segue pelo caminho de antes.

Testes: `tests/test_molas_no_pe_metalico_met20j.py`, com o balanço sobre base elástica e a estática feitos à mão.

Capturas: `docs/capturas/MET.20j-*.png`, por `tools/bench/capturar_met20j.py`.

Pendências: placa de base e chumbadores ligados à fundação lançada.
