## 29/11/2026 — PG.19: opção da envoltória mínima pelo octógono circunscrito

Pedido do Eng. Rodrigo («veja tudo que é possível desligar no processamento global»). Depois do PG.18, cada lance
do pilar retangular ainda verifica as 1040 seções do arranjo que passa, e 960 delas são os 24 pontos da envoltória
mínima (11.3.3.4.3) de cada N.

O que mudou:
- critério `pilares_envoltoria_minima_pontos` (Pilares: armadura longitudinal), opções «Elipse com 24 pontos»
  (padrão, o cálculo de antes) e «Octógono circunscrito (8 pontos)»;
- `OpcoesPilar.envoltoria_octogono` põe `n_pontos_envoltoria=8` e `envoltoria_circunscrita=True` nos argumentos do
  lance (só com a opção: o padrão passa os mesmos argumentos de antes);
- `secoes_lance.secoes_envoltoria_minima(..., circunscrita)`: os vértices do polígono circunscrito, raio
  1/cos(π/n) na afinidade (Mxx, Myy). HIPÓTESE CONSERVADORA (D-982): com a curva resistente convexa, a elipse
  inteira fica dentro.

Medição: 10 lances do edifício de teste sem vento, 55 para 31 s, mesmos arranjos e mesmo aproveitamento máximo.
Teste novo `tests/test_pilar_envoltoria_octogono_pg19.py` (oráculo: os vértices à mão para Mxx = 20 e Myy = 10, e a
distância de cada lado à origem igual a 1 no espaço normalizado); contagens das categorias atualizadas.

Pendência: conferir no TQS como o CAD/Pilar verifica a envoltória mínima.
