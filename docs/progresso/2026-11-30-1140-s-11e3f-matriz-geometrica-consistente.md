## 30/11/2026 — S.11e3f Matriz geométrica consistente no P-Δ, como o TQS

Item: S.11e3f (cortante dos pilares internos da laje lisa com P-Δ acima do TQS, R2 em C30).

O que mudou:
- `nucleo.rigidez_geometrica(n, L, consistente)` e `Elemento.kg_consistente`: além da «corda» N/L, a matriz geométrica
  consistente da barra (funções de forma cúbicas, nos dois planos de flexão, com o sinal de θy do plano x-z).
- `snapshot.resolver_snapshot` lê o parâmetro `p_delta_matriz_consistente` e marca as barras do passo 2 do P-Δ.
- Critério novo `p_delta_matriz_consistente` (Análise global, padrão 1, como o TQS; 0 volta à «corda»). D-1053
  respondida pelo Eng. Rodrigo (cartão «Consistente, como o TQS»); nota de alteração no ADR-0015.
- Testes: `tests/test_p_delta.py` com o oráculo 3 (balanço à mão com a matriz condensada, u = 0,0088248 m, conferido
  pela solução exata da viga-coluna de Timoshenko e Gere a 0,02 %, nos dois planos), a estrutura da matriz (simetria,
  corpo rígido) e o pilar do γz pelo snapshot com o padrão. Os testes de `test_estabilidade_favt` continuam com os
  oráculos da «corda» e fixam o critério em 0.

Resultado na R2 (números só na pasta privada): o momento P-Δ dos pilares quase não muda e o cortante dos pilares
internos cai cerca de um quarto, mas ainda fica acima do TQS. Parte do resíduo o cálculo independente do .POR também
tem; o resto vem das normais do passo 1, diferentes das do TQS (S.11e3g).

Pendências: S.11e3g (conferir as normais do passo 1 contra as do TQS).
