## 26/12/2026 — AS.9i5: carga concentrada do steel deck no radier, nos tubulões e na interação solo-estrutura

**O que mudou**
- O radier se dimensiona com a força em todas as posições: solo, recalque, flexão, cortante, punção e estacas (D-4222).
- Os tubulões, as estacas, as sapatas em malha e a bacia de recalques recebem a força nas posições que mais pedem de cada fundação (D-4223).
- Mudar a carga do steel deck, a distribuída ou a concentrada, troca o que ficou guardado do pórtico, da interação e das vigas do global. Antes, a janela da interação e o
  processamento seguinte podiam usar a carga antiga (defeito anterior a este item).
- O aviso da Central cita só o que falta: flecha e fissuração das vigas de concreto, vigas protendidas, consolos e planta de cargas.
- AS.9l1 e AS.9i: visual aprovado, itens concluídos no roadmap.

**Reprocessar:** os edifícios com «Carga concentrada» preenchida no steel deck. Os outros não mudam. Quem mudou a carga do steel deck e
processou de novo na mesma sessão também deve reprocessar, depois de atualizar.

**Testes:** `tests/test_carga_concentrada_radier_as9i5.py`, com o equilíbrio da força em cada posição e a conferência contra todas as posições.

**Achado:** no Modelo VI a soma das reações do solo passa da carga em 0,1 a 0,2 % em qualquer caso, com ou sem a força (sobrecarga de 150 kN, reação de 150,18). É anterior a este
trabalho e fica a favor da segurança; a causa não foi investigada.

**Pendências:** entra na pilha, depois do #2735. Fila: AS.9i6 (vigas protendidas e consolos) e AS.9i7 (flecha, fissuração e planta de cargas).
