## 28/11/2026 — ES.4: dimensionamento dos pilares mais rápido, mesmo resultado

Pedido do Eng. Rodrigo (28/11/2026 05h48 UTC, thread de otimização geral): melhorar a velocidade de processamento.
No diagnóstico, os pilares eram 63 % do processamento global do edifício-modelo (378,9 s de 602,6 s).

## O que mudou

Medi um lance (P1, 20 combinações). 92 % do tempo ia para `integracao.resultantes`, chamada 62 mil vezes. Cada
chamada integrava um plano de ruína com cerca de 40 operações do numpy em vetores pequenos. Metade das chamadas eram
as 13 amostras de t de cada direção (`elu._t_para_normal_calculado`); a outra metade vinha das buscas de raiz (brentq).

- `integracao._resultantes_inclinado`: a mesma conta de `_integrais_concreto` com grau 1, sem a sobrecarga:
  - mínimo/máximo no lugar de `np.clip`;
  - os dados do concreto (εc2, σ pico, n, quebras) guardados com a geometria da seção;
  - sem as potências u**0 e v**1;
  - a geometria lida uma vez por chamada.

  São as mesmas operações, na mesma ordem, e as mesmas reduções do numpy.
- `integracao.resultantes_varios`: vários planos numa conta só, vetorizada no eixo dos planos, com as mesmas reduções
  por plano. O plano uniforme e o plano com um lado paralelo à linha neutra vão um a um.
- `elu._ruinas`: as 13 amostras de t de uma direção vão para a memória da seção numa chamada só.
- `_momentos_de_area`: os momentos de área do plano uniforme (t = 0 e t = 3) ficam guardados com a geometria.

## Conferência

- `tests/test_integracao_rapida.py` (18 testes) compara o resultado, bit a bit, com a conta original reproduzida no
  teste. Cobre:
  - planos de ruína de 9 direções e 17 valores de t;
  - seções retangular C30 e C70, 2ª ordem com fluência, estádio II, concreto descontado, dois aços, circular, em L e
    vazada.
- Edifício-modelo, os 100 lances de pilar por `dimensionar_pilares` com 3 processos, a partir dos mesmos esforços de
  ELU:
  - main: 335,6 s;
  - ES.4: 189,9 s (−43 %).

  Os 100 resultados são iguais campo a campo, com os floats comparados em hexadecimal (0 diferentes).
- Testes de seção e de pilares: 443 passaram. `test_secao_memoria::test_memoria_tem_limite` passa porque os dados
  fixos do concreto ficam fora da memória que recomeça.

## Pendências

- O que resta é a busca de raiz em θ e em t, uma integração por avaliação. Acelerar mais exigiria mudar o algoritmo
  (partida pela direção vizinha, por exemplo), e o resultado deixaria de ser idêntico. Isso fica para depois e só
  com o ok do Eng. Rodrigo.
- A suíte completa roda pela fila de CI (regra do projeto).
