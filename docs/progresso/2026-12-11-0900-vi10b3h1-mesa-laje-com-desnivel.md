## 11/12/2026 — VI.10b3h1 Mesa da viga com laje de topo fora do da viga

- Item: VI.10b3h1 (OBRA-8, V327 acima do TQS, D-1855).
- Achado: no RELGER.LST do TQS, as 8 vigas da OBRA-8 com laje maciça vizinha em desnível menor que a espessura
  saem com «BCs» = 0 desse lado (sem mesa). O Estructo montava a mesa T.
- Mudança: `portico.abas` deixa o lado sem mesa quando 0 < desnível < espessura da laje (aviso K2-MESA-DESNIVEL);
  critério `portico_mesa_laje_com_desnivel` (0 = como o TQS, 1 = mantém a mesa). D-1856.
- Testes: `tests/test_portico_mesa_laje_rebaixada_d1856.py` (4, oráculo à mão: iy = 0,15·0,5³/12 na retangular);
  `test_mesa_nervurada_d1056.py::test_desnivel_menor_que_a_capa_mantem_a_mesa` liga o critério (precedente D-1557).
- OBRA-8: V327 Mk+ 25,9 → 21,8 kN·m (TQS 17,0, dentro); 04-TIPO_02 234 → 255 vigas dentro.
- Pendências: VI.10b3h2 (carga do P956 no LAZER; V306 20,2 × 9,6).
