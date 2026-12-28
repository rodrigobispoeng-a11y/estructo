## 27/12/2026 — AS.6i: encontros que faltavam no piso metálico

- Viga U de mesa de 50 mm: com parafuso de 5/8", o do montante do guarda-corpo sai 2 mm do meio da mesa, e a chave cabe ao lado do rodapé (D-4431).
- Viga lançada, mudada ou apagada depois do piso, mesmo sem ligação: as nervuras param nela e o parafuso que ficaria em cima da alma muda de lugar, na mesma ação e com um só Ctrl+Z (D-4432).
- Viga de concreto: a travessa do requadro não entra mais no lugar dos chumbadores, e o aviso diz a que distância a borda da abertura precisa ficar (D-4430). Em 80 pisos sorteados eram
  406 choques e 76 faltas de lugar para a chave; em 100 sorteados depois da correção, nenhum.
- «Conferir modelo»: no perfil dobrado o canto arredondado deixa de contar como borda do furo (D-4431), e a conferência não para mais quando o sólido de uma peça não fecha.
- Tempo de refazer o piso com uma ligação lançada junto dele: num piso de 35 aberturas, com guarda-corpo, de 4,7 para 2,3 s. Com a main de 28/12, que passou a gerar o piso duas vezes ao refazê-lo (D-4242), a mesma conta vai de 7,5 para 3,7 s. O resultado é o mesmo, peça a peça, em 160 pisos sorteados.
- A revisão independente achou três casos, corrigidos: a ponta de viga cortada em ângulo deixava de ser acusada, a viga apagada deixava as nervuras cortadas no meio do vão, e a viga nova em U ou tubo
  ficava embaixo do parafuso.
- Os projetos abrem como estavam; a mudança aparece ao reaplicar o piso, ou ao lançar algo junto dele.

Pendências (AS.6j): o que se muda à mão numa chapa do piso se perde quando ele se refaz; borda da abertura rente à junta das peças; aviso do grampo perdido; requadro de perfil trocado à mão quando o piso muda de cota.
Roteiros: `tools/bench/refazer_piso_com_ligacao.py` e `tools/bench/capturar_as6i.py`.
