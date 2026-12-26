## 30/11/2026 — K.3d5k2a: punção com o cortante da viga que chega pelo trecho rígido (D-1078)

- Item: K.3d5k2a (preparo para ligar `grelha_trecho_rigido_vigas` por padrão).
- O que mudou: `estructo/puncao/do_modelo.py` (`_barras_de_viga_no_pilar`): os nós do pilar incluem a ponta do elo
  rígido da viga (motivo `trecho_rigido_viga`); o elo não leva carga, a força da barra nessa ponta é a do nó do pilar.
- Teste: `tests/test_puncao_do_modelo.py::test_fsd_desconta_o_cortante_da_viga_pelo_trecho_rigido` (equilíbrio do
  pilar com os nós achados pela geometria; falha sem a mudança).
- Pendência: K.3d5k2 (padrão 1; testes das molas G7 e diagramas das vigas sobre pilares largos).
