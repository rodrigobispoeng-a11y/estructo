## 11/12/2026 — PG.37: método geral dos lances esbeltos sem refazer a mesma conta da seção

Fatia da frente «Processamento quase instantâneo». Com o #1352 (D-1842, lances com λ > 90 pelo método geral) os
pilares da OBRA-3 passaram de 91 s para ~1570 s (3 processos). O perfil (1 processo): 73 % nas barras do método geral
(`metodo_geral_obliquo.analisar_barra_obliqua`), e dentro delas o Newton da seção nó a nó.

O que mudou (o mesmo resultado, bit a bit):
- `LeiSecao2D.curvatura` guarda, na própria lei (uma barra), o resultado de cada (Mx, My, plano de partida), com o
  sinal dos zeros na chave: os nós das pontas repetem o mesmo ponto em cada iteração e em cada tentativa da busca
  linear do Newton da barra, e na carga nula (sinal inicial) todos os nós são o mesmo ponto.
- A tangente no plano final sai do próprio Newton da seção (`equilibrio._newton(..., tangente=True)`: a mesma
  `esforcos` no mesmo plano), sem a integração de novo; a escala da seção uma vez por lei.
- `lance_metodo_geral`: a lei sem fluência só é montada quando é ela que vale (antes, montada e descartada).

Medida (OBRA-3, pórtico guardado, 1 processo, só os pilares P9, P13 e P21): 1074 → 795 s; resultados (repr dos
lances, arranjos, recusas e avisos) IGUAIS.

Testes: `tests/test_metodo_geral_rapido_pg37.py` (tangente do Newton igual à da `esforcos`; curvatura com memória
igual à conta sem ela, com o zero negativo; barra inteira igual com a memória desligada).
