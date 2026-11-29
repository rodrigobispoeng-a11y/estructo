## 28/11/2026 — Piscina: paredes acompanham a laje de fundo (pedido do Eng. Rodrigo, 16h40 Cuiabá)

Pedido: «Para modelar a altura da piscina e os diferentes níveis: primeiro o perímetro da piscina, paredes divisórias.
As lajes de fundo é definido o nível de fundo e as paredes acompanham a laje de fundo».

- `modelo.piscinas.trechos_no_fundo`: cada trecho da linha média se divide onde muda a laje de fundo embaixo dele; a
  divisa cai na linha média da parede divisória que a cobre (o degrau); cada parte desce à face inferior da laje dela
  (a mais baixa, se duas se encontram). `altura_na_piscina` para o título «t/H» da planta.
- `piscinas.modelo.entrada_da_piscina`: as partes viram paredes de cálculo PA1.1a, PA1.1b...; a altura lançada não
  vale na piscina; parte sem laje de fundo embaixo é recusada.
- 3D (`solidos_da_parede`): com um fundo só, a projeção inteira; com mais de um, um prisma por parte.
- Painel da parede: ajuda da altura explica a regra.
- Testes: `test_piscina_prainha.py` agora lança como o Eng. Rodrigo (perímetro inteiro + divisória, altura lançada
  9 m de propósito) e confere as partes, as bases, as plantas e o 3D à mão; `test_piscina_ps3b_planta` com H = 1,35 m
  (topo 1,10 até −0,25) e `test_parede_sem_laje_na_base_recusada` com a parede fora do fundo.

**Adendo (17h11 Cuiabá):** «Considere o detalhamento de piscina na escala 1:25»: as plantas do fundo passam a 1:25
(antes na escala das plantas de lajes); o corte das paredes já era 1:25. Na planta do fundo pequeno (prainha), as
barras, as faixas e o nome mudam de lugar até nenhum texto encostar em outro, e o título da parede se afasta para fora
se encostar num texto de ferro (teste `test_textos_das_plantas_nao_se_tocam`).
