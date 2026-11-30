## 28/11/2026 — ES.5: flechas das vigas 47 % mais rápidas, mesmo resultado

Pedido do Eng. Rodrigo (28/11/2026 05h48 UTC, otimização geral). No processamento global, «Grelhas e vigas» levava
172 s e o maior peso eram as flechas. A flecha de cada viga é a grelha não linear de Branson, cerca de 22 iterações da
grelha inteira por viga.

## O que mudou

- `nucleo._dados_do_elemento`: as matrizes de cada elemento ficam guardadas pela chave exata do elemento e das
  coordenadas dos nós (bytes do pickle, que distinguem até o sinal do zero).
  - No edifício-modelo, de uma iteração para a outra só ~12 de 2 572 elementos mudam. Nas iterações das 3 primeiras
    vigas do Tipo houve 2 794 elementos distintos em 118 312 montados.
  - A memória tem limite de 6 000 elementos e recomeça ao passar dele.
  - `_Dados.globais()` guarda Tᵀ·kc·T e Tᵀ·fc.
- `els_grelha.resolver`: o comprimento, os eixos e as cargas locais de cada barra saem da primeira iteração. As
  estações usam `cm._no_ponto`, a mesma conta de `cm.esforcos_na_estacao`.

## Conferência

- `tests/test_solver_memoria_elementos.py` (8 testes) verifica:
  - o resultado igual bit a bit ao resolvido com a memória vazia;
  - que a troca de inércia, carga, comprimento, nó e sinal do zero não reaproveita a matriz antiga;
  - a flecha 5qL⁴/(384EI) da biapoiada;
  - o limite da memória.
- Edifício-modelo, as flechas das 27 vigas (servico, combinação quase permanente), main e ES.5 rodando lado a lado:
  - main: 382,2 s;
  - ES.5: 203,4 s.

  As 27 flechas são iguais (repr exato dos floats, 0 diferentes).
- `test_solver_nucleo`, `test_solver_snapshot` e `test_els_grelha_s4c`: passaram.

## Pendências

- Cada viga refaz a grelha não linear inteira com a sua armadura e a taxa mínima nas outras. Resolver todas as vigas
  numa grelha só mudaria o resultado (as outras vigas teriam a armadura real), então precisa do ok do Eng. Rodrigo.
