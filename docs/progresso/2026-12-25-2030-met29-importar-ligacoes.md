## 25/12/2026 — MET.29: ligações do projeto, dos nós ao 3D

Pedido do Eng. Rodrigo: criar a ligação de cada nó, editar, dimensionar e atualizar o 3D por um botão; pelos esforços, sugerir o mesmo detalhe para nós de mesmo perfil e esforços similares.

- **Nó**: no painel do nó, na vista «Nós e barras 3D», «Criar ligação» abre a calculadora com os perfis, os aços e as combinações que governam na face do pilar, na base ou na emenda. Nó que a
  calculadora ainda não trata mostra o motivo e aponta a macro.
- **Grupos**: a lista «Ligações do projeto» mostra todos os nós, com os esforços de cada um. «Sugerir grupos» junta os parecidos (30 %, ajustável). Dá para juntar, separar, calcular as que faltam e
  atualizar os esforços; o resultado continua valendo onde os esforços não mudaram.
- **Calculadora ligada**: o Calcular guarda o detalhe e o resultado no projeto. A faixa de cima diz de quais nós é o detalhe e se o 3D o repete.
- **Importar ligações**: só entra a que atende e está em dia com o modelo. Cada nó vira uma macro da MET.28 com as medidas calculadas, desfeita de uma vez. A que já existe no nó se refaz no lugar.
- Macro nova «Viga soldada» (a viga cortada na face do pilar, com solda de obra), porque a calculadora já tinha o tipo e o 3D não.
- Só no edifício metálico. Nenhum desenho de concreto armado, protendido ou pré-moldado muda, nem o cálculo da estrutura.

Dúvidas: D-3260 (esforços e combinações), D-3261 (grupos), D-3262 (viga dos dois lados do pilar, aberta e avisada na tela), D-3263 (o que o 3D não repete).

Testes: `tests/test_ligacoes_do_projeto_met29.py` (esforços contra viga biapoiada e balanço à mão, grupos, medidas de chapas e furos no 3D) e `tests/test_ligacoes_do_projeto_tela_met29.py`.
Capturas: `tools/bench/capturar_met29.py`.

Revisão independente: reprovou a primeira versão. Corrigido, com teste para cada ponto: a combinação de menos compressão saía da conta; juntar um nó a uma ligação de esforços digitados a deixava
«Pronta» sem os esforços dele; a calculadora aberta não recebia os esforços novos; trocar o aço nos critérios não desatualizava; pilar que nasce em viga, laje ou outro pilar ganhava placa de base;
parafuso de 16 mm virava 5/8"; parafuso por atrito ia ao 3D como comum. Segunda rodada, também com testes: a
ligação de esforços digitados passou a conferir o encontro e o perfil do nó, e não o de qualquer lance do pilar.

Pendências: MET.29b e MET.29c no roadmap.
