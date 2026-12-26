## 27/12/2026 — AS.9i7: carga concentrada do steel deck na flecha, na fissuração e na planta de cargas

**O que mudou**
- A flecha e a abertura de fissuras das vigas de concreto recebem a força, na pior posição de cada vão (D-4226).
- As envoltórias da planta de cargas também, nos dois modelos (D-4227). O desenho da tabela não muda.
- O aviso da Central fica só para dois casos: o critério que manda usar só a grelha nas vigas, e a viga de concreto que apoia barra metálica solta com a força em cima.

**Reprocessar:** os edifícios com vigas de concreto e «Carga concentrada» preenchida no steel deck, e gerar de novo a planta de cargas.

**Testes:** `tests/test_carga_concentrada_flecha_planta_as9i7.py`: viga biapoiada à mão, o equilíbrio na fundação e a conta direta com todas as posições.

**Pendências:** entra na pilha, depois do #2755. A fila da carga concentrada fica vazia.
