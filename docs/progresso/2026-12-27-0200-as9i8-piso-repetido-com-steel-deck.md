## 27/12/2026 — AS.9i8: piso repetido com steel deck diferente em cada ocorrência

**O que mudou**
- A flecha e a fissuração das vigas de concreto tomam a ocorrência do piso com o steel deck que mais pede, e não só a primeira (D-4228). Antes, a laje lançada só no segundo piso
  de um pavimento repetido ficava fora do serviço das vigas.
- Na protendida, o cabo é o da ocorrência que pede mais cordoalhas, conferido com as cargas das outras; a calculadora recebe do pórtico a ocorrência de maiores momentos,
  o positivo mais o negativo.
- Vale também para a pré-moldada por fases, a janela «Flechas», a curva carga × flecha e o ELU das vigas dimensionadas só pela grelha.
- O piso igual em todas as ocorrências fica com os mesmos números e o mesmo tempo.

**Reprocessar:** os edifícios com pavimento repetido e steel deck diferente entre as ocorrências, sobre vigas de concreto.

**Testes:** `tests/test_steel_deck_por_ocorrencia_as9i8.py`: três forças nos quartos do vão, à mão, e a mesma obra com a laje na primeira ocorrência; a protendida, também com balanços.

**Pendências:** entra na pilha, depois do #2780. Achado, de antes e também na `main` (AS.9i9): o peso e as cargas das barras metálicas soltas apoiadas em viga de concreto entram no
dimensionamento dela, mas não na flecha nem na fissuração.
