## 27/12/2026 — AS.9i7: carga concentrada do steel deck na flecha, na fissuração e na planta de cargas

**O que mudou**
- A flecha e a abertura de fissuras das vigas de concreto recebem a força, na pior posição de cada vão (D-4226).
- As envoltórias da planta de cargas também, nos dois modelos (D-4227). O desenho da tabela não muda.
- Entra também a força que chega à viga por fora da grelha: pilar que nasce nela, barra metálica solta e outra repetição do piso.
- Correção do que já estava pronto (D-4220, D-4221): a força se resolve no mesmo pórtico da combinação. Na viga de transição ela saía do pórtico principal e se somava aos
  diagramas do enrijecido, com menos momento do que o devido (num caso com 100 kN, 900,6 contra 1.065,2 kN·m).
- Tempo: com 30 vigas, 3 pisos e 516 posições, o dimensionamento das vigas caiu de 164 para 61 s; sem a força são 11 s.
- O aviso da Central fica só para o critério que manda usar só a grelha nas vigas.

**Reprocessar:** os edifícios com vigas de concreto e «Carga concentrada» preenchida no steel deck (nas vigas de transição, o aço pode aumentar; nos pilares e nas fundações os esforços mudam um pouco), e gerar de novo a planta de cargas.

**Testes:** `tests/test_carga_concentrada_flecha_planta_as9i7.py`: viga biapoiada à mão, o equilíbrio na fundação e a conta direta com todas as posições.

**Pendências:** entra na pilha, depois do #2755. Fica em aberto, de antes: no piso repetido, o peso e a
sobrecarga do steel deck que só existe em outra ocorrência não entram na flecha nem na fissuração (AS.9i8).
