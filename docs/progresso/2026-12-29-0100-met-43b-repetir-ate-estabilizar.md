## 29/12/2026 — MET.43b, repetir esforços e ligações até a rigidez estabilizar

- Na lista «Ligações do projeto», «Repetir até estabilizar» atualiza os esforços, calcula as ligações de viga e leva a rigidez ao pórtico, quantas vezes for preciso, até 8 (o usuário muda).
- A janela nova mostra cada repetição: a ponta no pórtico, a ponta pelo cálculo, a rigidez, o momento e o uso. O que estabilizou e atende vai ao modelo num desfazer só. Quando não estabiliza, o
  modelo não muda e a janela diz por quê (D-4491).
- Os botões da lista passaram a duas linhas: os do detalhe e os do pórtico.
- Testes: pórtico de um vão com ligação que perde rigidez em linha reta com o momento, resolvido à mão por uma equação do 2.º grau; momento a até 2 % em quatro casos, dois deles que iriam e voltariam.
- Galpão pequeno, com elementos finitos de malha de 80 mm: 3 repetições. O momento da ligação do mezanino caiu de 76,4 para 65,6 kN·m e o uso, de 98 % para 84 %.
- Tela conferida em `docs/capturas/met43b-*.png` (`tools/bench/capturar_met43b.py`).
- Fila: base, emenda e cumeeira (MET.43c); viga agrupada; rigidez de lado; calcular várias ligações ao mesmo tempo em processos.
