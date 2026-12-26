## 26/12/2026 — MET.29j: dupla cantoneira no nó de treliça, na conta e no 3D

- A lista «Ligações do projeto» reconhece o nó de treliça com diagonais e montantes de dupla cantoneira e também com o banzo de dupla cantoneira, como na tesoura (D-3268). A calculadora abre com as duas
  peças de cada barra e a chapa do afastamento delas.
- A macro «Chapa de nó» aceita a dupla cantoneira: a chapa fica entre as costas, com uma só linha de furos nas três peças. No banzo duplo ela entra entre as duas e é parafusada nele, com a quantidade e a linha
  de furos em dois campos novos («No banzo de duas cantoneiras» e «Linha dos furos do banzo»). A chapa posta à mão já nasce com a espessura certa.
- O montante de dupla cantoneira da tesoura nasce com as costas no plano dela, e as duas metades ficam iguais.
- As chapas de nó postas à mão nas duas pontas de um U ligado pela mesa ficam do mesmo lado dele.
- Junção com os perfis compostos (AS.4a) e a geometria real (MET.33). A leitura das ligações parava com erro num edifício com dupla cantoneira. A viga soldada num pilar e parafusada no outro virava um nó do pilar
  errado na prancha. As abas da cantoneira voltavam a ocupar o mesmo canto na vista da ligação. `_entra`, do teste da calculadora, contava os pontos das curvas como nós da malha.
- Revisão: a macro recusa os parafusos do banzo, ou a chapa soldada, que passem da ponta dele. A conta supõe o banzo contínuo, e com muitos parafusos perto da ponta o nó saía como pronto no 3D.
- Testes em `test_no_de_trelica_duas_pecas_met29j.py`: os 13 nós de uma tesoura comparados, furo a furo e barra a barra, com a geometria da análise.
- Capturas: `docs/capturas/met29j-*.png` (`tools/bench/capturar_met29j.py`).
- Pendências: dois U laminados costas com costas, chapas espaçadoras como peças, nó do apoio e da cumeeira, tubos.
