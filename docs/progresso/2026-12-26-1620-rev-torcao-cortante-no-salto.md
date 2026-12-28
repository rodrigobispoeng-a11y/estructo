## 26/12/2026 — REV: a torção e o cortante não dependem mais do sentido da barra

Revisão linha a linha pedida pelo Eng. Rodrigo em 26/12. Um mesmo edifício foi processado como está e espelhado; as armaduras têm de ser as mesmas.
Duas leituras mudavam com o sentido em que a barra está guardada:

- **Torção da laje maciça** (`lajes/wood_armer.py`): a torção da barra da grelha era lida só na ponta inicial e usada nas duas. Com pilar que nasce na
  laje fora das linhas da malha, a carga dele entra com momento no meio da barra e a outra ponta tem outra torção. Na L4 da cobertura do
  EST-OP-TRANSICAO, o momento positivo saía 28,0 ou 31,6 kN·m/m conforme o lado (até 11 % menor). Agora cada nó usa a torção da ponta dele.
- **Cortante do vão nos 13 pontos** (`vigas/dimensionamento.py`): com um ponto em cima da carga concentrada, valia só um lado do salto. Na V5 da transição,
  256,0 ou 269,9 kN. Agora vale o maior dos dois lados, como a torção já fazia.

**Reprocessar:** lajes maciças com pilar que nasce nelas ou com carga concentrada fora das linhas da malha; vigas com carga concentrada (viga ou pilar
que apoia) em cima de um dos 13 pontos do vão.

Placares antes e depois, linha a linha: iguais nas nove obras-padrão conferidas com o TQS (OBRA-PADRAO, NIVEIS, GEOMETRIA-2, OBLIQUA, VAOS, LAJES,
CARGAS-16B, TRANS-5 e TRANS-16). Nenhuma delas tem o caso; ele aparece no EST-OP-TRANSICAO.

Testes: `test_lajes_wood_armer_d2466.py` (momento concentrado na barra) e `test_vigas_cortante_13_pontos_d2306.py` (carga em cima do ponto, nos dois
sentidos), com a conta à mão.
