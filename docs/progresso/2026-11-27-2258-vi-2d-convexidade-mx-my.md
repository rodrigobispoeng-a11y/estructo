## 27/11/2026 — VI.2d: curva Mx-My não convexa; propriedades 4 e 5 corrigidas (D-697)

Thread «Corrigir teste instável da curva Mx-My», pedida pelo coordenador depois da falha do CI do #677 (o #677 não
mexe nesse código; a versão do Hypothesis do Windows sorteou um caso que a do Linux não sorteava).

O que mudou (só `tests/test_vi2_pilares_propriedades.py`, nenhum código do motor):
- Propriedade 4: «a curva Mx-My é convexa» virou «todo ponto de ruína da curva em N tem aproveitamento 1»
  (`test_pontos_de_ruina_estao_no_contorno`, TOL 1e-6).
- Propriedade 5: «a reta da 17.2.5 com α = 1 fica dentro» virou «os eixos MRd,xx e MRd,yy têm aproveitamento 1»
  (`test_eixos_da_17_2_5_estao_no_contorno`).
- Cálculo independente no teste (`_OraculoQuadratura`: quadratura adaptativa dupla, NBR 6118:2023 8.2.10.1, 8.3.5,
  8.3.6 e 17.2.2 escritas à mão) e três casos fixos em que a curva é côncava, com o motor igual ao oráculo a 1e-6:
  C80 do CI (0,0023 %), C20 perto da tração pura (1,6 %) e a reta da 17.2.5 em C70 (0,064 %).

Achado (D-697): a superfície do ELU da 17.2.2 não é convexa (limite de deformação, não limite plástico). Perto da
tração pura, a troca da barra que fixa os −10 ‰ faz quina para dentro em todas as classes; em C55 a C90 há trechos
côncavos no domínio 4. O motor estava certo; a hipótese do teste é que estava errada. Nenhum resultado de projeto muda.

Testes: `tests/test_vi2_pilares_propriedades.py` inteiro (perfil «padrao») e as propriedades 4 e 5 com 1 500 exemplos
de semente aleatória, duas vezes cada.

Decisão: D-697 decidida pelo Eng. Rodrigo em 27/11/2026, 23h02 (Cuiabá): regras exatas e 3 casos fixos.

Pendências: a falha `test_nomes_das_entradas_do_progresso` do mesmo CI
é do próprio #677 (entrada começando com `# ` em vez de `## `).
