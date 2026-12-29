## 26/12/2026 — AS.9i3: carga concentrada do steel deck na fundação e nas terças contínuas

**O que mudou**
- As sapatas, os blocos e as brocas passam a receber a carga concentrada do piso, nas posições que mais pedem de cada um (D-4129).
- A terça contínua com transpasse também, com a sobrecarga em vãos alternados.
- O aviso da Central agora só cita o que falta: peças de concreto, radier, tubulões, interação solo-estrutura (recalques e armadura das estacas) e a planta de cargas.

**Reprocessar:** os edifícios com «Carga concentrada» preenchida no steel deck. Os outros não mudam.

**Testes:** `tests/test_carga_concentrada_fundacao_as9i3.py`, com o equilíbrio de cada posição e a viga de dois vãos à mão.

**Pendências:** entra na pilha, depois do #2717. Fila: AS.9i4 (vigas e pilares de concreto, radier, tubulões, interação solo-estrutura e planta de cargas).
