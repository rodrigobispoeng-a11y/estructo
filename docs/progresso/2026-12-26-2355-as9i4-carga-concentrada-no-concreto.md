## 26/12/2026 — AS.9i4: carga concentrada do steel deck nos pilares e nas vigas de concreto

**O que mudou**
- Os pilares de concreto se dimensionam com a força nas posições que mais pedem de cada lance (D-4220).
- As vigas de concreto armado também, com as posições em cima delas e as das outras peças que dão os extremos (D-4221).
- O aviso da Central cita só o que falta: flecha e fissuração das vigas de concreto, vigas protendidas, consolos, radier, tubulões, interação solo-estrutura e planta de cargas.

**Reprocessar:** os edifícios com «Carga concentrada» preenchida no steel deck. Os outros não mudam.

**Testes:** `tests/test_carga_concentrada_concreto_as9i4.py`, com a viga articulada à mão e a conferência contra todas as posições.

**Pendências:** entra na pilha, depois do #2732. Fila: AS.9i5 (radier, tubulões, interação solo-estrutura, planta de cargas, flecha e fissuração, vigas protendidas e consolos).
