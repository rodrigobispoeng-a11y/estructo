## 24/12/2026 — P.12e1c2: consolo dimensionado e detalhado no processamento global

**O que mudou**
- O processamento global, junto com as vigas, dimensiona cada consolo com a reação da viga que assenta nele e gera o detalhe de armadura no padrão da calculadora
  (`estructo/aplicacoes/consolos_do_modelo.py`). Consolos iguais da planta saem num desenho só («C1=C2», «2X»), com a tabela de ferros somada. Fica na pasta «Pré-moldados» e vai para a folha das peças.
- A carga é a maior entre a reação da análise, em que a viga ainda é contínua, e a da viga articulada nas pontas.
- O que não atende sai com a fôrma e a tarja «IMPOSSÍVEL DIMENSIONAR». O consolo sem viga e o que fica na lateral de outra viga viram aviso.
- Dois critérios novos: γn do consolo (1,2) e força horizontal mínima (0,165 da vertical). Hipóteses na D-2833.
- Traz para este ramo a calculadora de consolo (PRs 2060, 2072 e 2087), ainda fora da main.

**Testes:** `tests/test_consolo_global_p12e1c2.py`, com a reação à mão (wL/2 e ΔM/L) e a comparação com a calculadora.

**Captura:** `docs/capturas/p-12e1c2-detalhe.png` (reação de 280 kN de cálculo, imposta só para a captura).

**Pendências**
- PRE.5c: viga na aba e sobre outra viga. PRE.6: ligação articulada na análise e excentricidade do consolo no pilar. Força horizontal do vento e aparelho de apoio no modelo.

**Revisão (1ª rodada, reprovado):** no apoio do meio e no balanço a reação era lida em cima do eixo, onde o diagrama salta, e saía quase zero. Agora vale a das estações fora do
pilar, prolongada até o eixo, com testes à mão de dois vãos, vãos desiguais, balanço e salto espalhado. O aço do consolo passou a somar no consumo do edifício, as repetições do pavimento
deixaram de contar em dobro, a falha da grelha sai com o motivo e a folha fica desatualizada quando muda qualquer consolo do grupo.

**Revisão (2ª rodada, reprovado):** com carga concentrada entre a última estação e o pilar, a leitura pegava o valor do outro lado da carga. Agora pega o do lado do pilar, com teste nos dois
lados da viga espelhada. No consumo por peça, o concreto e o aço do consolo ficam na mesma linha.

**Revisão (3ª rodada):** aprovado. As três observações menores estão na D-2833.

**Aprovação visual:** o Eng. Rodrigo aprovou em 24/12/2026 (04h53 UTC) as telas da PRE.5a, da P.12e1c1 e da PRE.5b e este desenho.
