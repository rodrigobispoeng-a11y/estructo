## 28/12/2026 — AS.2u: chapa solta entre duas longarinas na peça do IFC

- A chapa que não encosta em nenhum perfil no arquivo ia ao mais perto. No meio de dois, o arredondamento escolhia um deles, e o giro do edifício no programa podia trocar a escolha: a revisão
  do mesmo IFC passava a carga de uma longarina para a outra. Agora ela se divide entre os perfis à mesma distância (até 1 cm), e a conta é feita nos eixos do arquivo.
- No edifício lido antes, se o usuário já tinha mudado ou repartido à mão esse peso, as barras da peça ficam como ele deixou, com o aviso.
- Limite: a chapa solta bem em cima do nó que parte um perfil inclinado pode passar de um trecho para o vizinho com o giro (122 mm no caso medido); o total não muda. Já era assim.
- Testes: chapa no meio, 4 mm fora dele e perto de cada longarina, com quatro giros; peso e lugar por conta manual.
- Reler: a escada lida de IFC com degrau solto no meio ganha a repartição nova na próxima revisão do arquivo.
- Fila: barra quase de prumo da peça soldada, mudada no programa num edifício girado, que volta a ser a do arquivo se a peça também mudar nele (sai aviso).
