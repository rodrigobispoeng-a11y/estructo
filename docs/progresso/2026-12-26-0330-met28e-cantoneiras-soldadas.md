## 26/12/2026 — MET.28e: cantoneiras soldadas na calculadora de ligações

- Calculadora «Ligação metálica»: em «Cantoneiras na alma da viga», as opções «Soldada na viga» e «Soldada no apoio». Os campos de parafuso e de solda seguem a escolha.
- Filete de borda nos elementos finitos: a aba gira no cordão e o contato a apoia. Entrou a conferência da perna máxima na borda (NBR 8800, 6.2.6.2.2). Escolhas na D-3422.
- «Ajustar até passar»: a perna para na máxima da borda; daí em diante cresce a espessura da aba.
- Detalhe em DXF: um símbolo de solda por peça, com «3 LADOS» na viga, e a nota de que a do apoio é só na ponta.
- «Importar ligações»: a cantoneira soldada vai ao 3D; a macro ganhou «Lados soldados no apoio».
- Fabricação: o aviso das vigas sem lugar para a ligação típica diz o motivo de cada uma.
- Elementos finitos: a primeira parcela da carga tem mais iterações para achar o contato; sem isso, a aba presa só na ponta parava em 0 % da carga.
- Revisão independente: três defeitos corrigidos (filas do apoio com vigas diferentes dos dois lados, cordão sem lugar junto do recorte e ajuste automático sem sobra na mesa).
- Testes com conta à mão em `tests/test_cantoneiras_soldadas_met28e.py`; capturas por `tools/bench/capturar_met28e.py`.
- Pendências: comparar um caso com o CYPE Connect; chapa de topo em viga com viga ainda não passa pela calculadora, então a viga recortada dela não é verificada (MET.28f).
