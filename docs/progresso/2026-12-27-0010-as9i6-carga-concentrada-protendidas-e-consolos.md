## 27/12/2026 — AS.9i6: carga concentrada do steel deck nas vigas protendidas e nos consolos

**O que mudou**
- As tensões em serviço, a flecha, o traçado e a calculadora das vigas protendidas recebem a força, na pior posição de cada seção (D-4224).
- Os consolos se dimensionam com a força junto do apoio, dos dois lados do pilar do meio também (D-4225).
- Todas as vigas ganham posições junto dos apoios do meio: a cortante e a reação ali saíam até 12 % menores na parcela da força.
- A parcela da laje junto do pilar entra no consolo em todas as combinações do pórtico, e a carga no balanço entra na flecha da protendida (defeitos anteriores).
- O aviso da Central cita só a flecha e a fissuração das vigas de concreto e a planta de cargas.

**Reprocessar:** os edifícios com «Carga concentrada» preenchida no steel deck; e os pré-moldados com consolo e vento, VTN, viga de transição ou pavimento repetido; e as protendidas com balanço, pela flecha.

**Testes:** `tests/test_carga_concentrada_protendidas_consolos_as9i6.py`, com a viga biapoiada, a contínua de dois vãos e o consolo à mão.

**Pendências:** entra na pilha, depois do #2743. Fila: AS.9i7 (flecha e fissuração das vigas de concreto e planta de cargas).
