## 18/11/2026 — Casos de detalhamento de vigas: ramos, estribo aberto, torção e grampos de ancoragem

Pedido do Eng. Rodrigo antes da fatia de pilares (variação de seção, pilar nascendo em viga, grampos de ancoragem,
estribos de 2/4/6 ramos, torção, estribos abertos e fechados). Feitos neste lote:

- Ramos automáticos pela distância máxima entre ramos (18.3.3.2) e detalhe «(4R)», «2x4 N5», estribos entrelaçados no
  corte e um porta-estribos por ramo (D-406). Teste `test_vigas_ramos_estribos.py`.
- Estribo aberto em U como critério (desligado), só sem torção e sem momento negativo no trecho (D-407). Teste
  `test_vigas_estribo_aberto.py`.
- Torção: barras ΔAsl em cima/embaixo e nas faces laterais com a pele; estribo sempre fechado; torção da grelha abaixo
  de 0,1 kN·m tratada como ruído (D-408). Teste `test_vigas_torcao_detalhe.py`. Porta-estribos e barras de torção
  iguais viram uma peça só; chamadas do corte agrupadas por camada.
- Grampos horizontais de ancoragem quando o gancho não cabe no apoio extremo (D-409). Teste
  `test_vigas_grampo_ancoragem.py`.

Pendências: pilar nascendo em viga e variação de seção (próximo lote); D-406 a D-409 aguardam o Eng. Rodrigo.
