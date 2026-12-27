## 26/12/2026 — MET.25l: soldas da alma da mísula

- As três soldas da alma da mísula têm resistência verificada: na mesa dela, na viga e no pilar ou na chapa de ligação. Antes saíam «Sem esforço» (D-4000).
- Na mesa e na viga, a alma leva sozinha o que entra na mísula pelo apoio, com o momento disso. No apoio, leva a parte dela na seção plana da viga com a mísula e no cortante.
- Com a alma soldada no apoio e a mesa não, as três ficam «Não verificada», com o motivo.
- A solda da alma curta na mesa, junto do apoio, já não se confunde com a da mesa nele (D-3929).

Revisão independente: reprovada na 1ª rodada. Corrigidos, com teste: o cortante que entra na alma pelo pilar não saía na solda dela na viga, contra a segurança quando ele é alto e o
momento, baixo ou de sinal contrário; e a alma curta, que recebia a força da mesa no apoio.

No pórtico de 20 m das capturas da MET.25i, com filetes de 6 mm, as três ficam entre 0,13 e 0,34 da resistência.

Obras já processadas: processe de novo as «Estruturas metálicas».

Testes: `tests/test_solda_da_alma_da_misula_met25l.py`, com as contas à mão. A tela não mudou.

Pendências: a solda da ponta da mesa na viga continua com a força inteira da mesa; com as da alma aprovadas, poderia levar só a da lamela de comprimento parcial (ANSI/AISC 360-16, F13.3).
