## 26/12/2026 — MET.28h: chapas na alma recortada da viga em viga, para a torção

- Na ligação de viga em viga com chapa de topo, a ponta recortada recebe uma chapa de cada lado da alma (D-4048). A W 410 × 38,8 com 2,76 kN·m, que levava 70 % da carga, passa com 68 % de uso na solda.
- Calculadora: «Chapas na alma» e «Além do recorte», no item «Recorte da viga». «Ajustar até passar» as põe sozinho quando é a alma que cede, também nas «Ligações do projeto».
- Detalhe em DXF: as chapas na elevação, cotadas, na lista e nas soldas. 3D: grupo «Reforço da alma recortada» na chapa de topo; o «Importar ligações» leva as mesmas medidas.
- Testes: `tests/test_ponta_recortada_reforcada_met28h.py`, com a torção plástica da alma feita à mão. Capturas: `tools/bench/capturar_met28h.py`.
- Revisão independente em duas passadas: soldas das chapas saíam «Sem esforço» no modelo, a alma coberta contava como soldada, a altura da chapa mudava entre a calculadora e o 3D no perfil soldado,
  e nervuras nas mesas eram lidas como chapas da alma. Corrigidos, com teste de cada um.
- Pendência: a torção de borda de vão e de quebra em planta só chega às ligações do projeto com a AS.9u9, que está noutro ramo.
