## 28/12/2026 — MET.43, rigidez calculada da ligação no pórtico

- A calculadora já media a rigidez e dizia a classe, mas o pórtico continuava com a ponta engastada ou articulada do modelo. Agora o programa compara as duas e avisa na lista «Ligações do
  projeto», na calculadora aberta pelo nó e na Central (ACO-08).
- O botão «Levar a rigidez ao pórtico» muda a ponta: rígida engasta, rotulada solta, semirrígida recebe a mola. Um desfazer volta tudo. Sem o botão nenhum resultado muda.
- A barra metálica solta ganhou a ponta semirrígida (`semirrigidas`), que acompanha inverter, dividir, unir, refazer a macro e a revisão do IFC. No painel ela aparece como «Semirrígido», com
  o valor da mola; escolher engastado ou articulado tira a mola.
- Mola sem ligação calculada em dia que a justifique sai na Central (ACO-09).
- Testes: pórtico de um vão por rotação e deflexão à mão, ida e volta da mola, classes, desfazer, dividir e unir, painel, lista e calculadora.
- Recalcular: ligação calculada antes desta versão não guardou a rigidez; calcule de novo para comparar.
- Tela conferida em `docs/capturas/met43-*.png` (`tools/bench/capturar_met43.py`). Com 240 pontas, levar tudo caiu de 7,0 para 0,6 s depois da revisão.
- Fila: base de pilar, emenda e cumeeira; viga agrupada; rigidez de lado; repetir esforços e ligação até a mola parar de mudar, num comando só (D-4490).
