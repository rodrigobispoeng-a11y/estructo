## 27/12/2026 — TK.5i: segunda coluna da chapa inclinada e tipo da solda no envio ao Tekla

- Rodada `--terceira` no Tekla 2025 (EST-TEKLA-01, sem salvar, 358 peças antes e depois): as 4 mudanças mandadas pelo Estructo na chapa inclinada deram certo, subindo e descendo, e o
  128 entrou com penetração total.
- A segunda coluna de furos da chapa inclinada fica na altura da primeira, como no Tekla.
- O tipo da solda mudado no Estructo vai ao componente.
- Na chapa inclinada, as alças e as cotas do 3D contam a largura na horizontal, a altura a prumo e a borda perpendicular à viga; digitar um vão muda o vão clicado.
- Tipo da solda passado a filete com a solda apagada no Estructo: fica na lista do que mudar no Tekla, e o envio segue.
- D-3822. Captura: `tools/bench/capturar_tk5g.py`.

- Rodada `--quarta` no Tekla 2025 (EST-TEKLA-01, sem salvar, 358 peças antes e depois): as 8 mudanças deram certo. Na placa de base, o tipo da solda do contorno deixou de ir ao lado de
  baixo, onde não há solda.
