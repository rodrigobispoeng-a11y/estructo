## 26/12/2026 — AS.4p, vento na cobertura em arco

- O telhado em arco passou a receber o vento da NBR 6123:2023 (Tabelas 15 a 17), das terças ao pórtico. Antes saía sem vento, com aviso.
- Vale para a tesoura «Arco», a de banzo curvo e as vigas curvas numa peça só. O pano da terça sobre a peça curva vai até a ponta dela.
- Aba Vento e relatório da metálica mostram os coeficientes das seis partes do arco e dos quartos do comprimento.
- Edifício metálico em arco já calculado: reprocessar. A sucção pode inverter o banzo inferior, que passa a pedir travamento.
- Testes: `tests/test_vento_em_arco_as4p.py`, com as resultantes à mão. O caso «arco» do teste da MET.21c2 passou a ser o de flecha acima da tabela, porque o
  de 1/5 agora se calcula. Capturas: `tools/bench/capturar_as4p.py`.
- Dúvidas: D-3980 e D-3981. A largura das pontas (0,1 do vão) foi lida na Figura 7-b, no PDF da norma. A figura da Tabela 7 abriu o item MET.21m.
- Revisão: duas rodadas. Corrigidos, com teste: arco abatido ao longo da geratriz e na sucção local, telhado que muda de forma no comprimento, topo plano e
  mansarda lidos como arco, também com terça dupla.

Ok visual do Eng. Rodrigo no cartão, em 26/12/2026.
