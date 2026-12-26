## 07/12/2026 — P.12d6d Chamada do último lance do pilar fora da linha do nível

- Item: P.12d6d (pendência do P.12d6c, PR #1088): no pilar retangular de 3 lances (P39 30 × 14 da prancha-modelo), a
  chamada em pé «4 N4 ø 10 C=270» da barra do último lance, que passa do topo com o prolongamento de 80 cm, ficava no
  meio da barra (6,50 a 9,20 m) e cruzava a linha do nível COB2 (8,40 m). Regra do Eng. Rodrigo de 22/11/2026: textos
  afastados das linhas.
- O que mudou:
  - `ferro_desenho.representacao`: no ramo geral (barra reta, formato do escritório) a chamada passa a respeitar
    `meio_chamada` (o ponto do trecho em que ela se centra, já usado na planta de lajes e no esticar do editor),
    projetado no trecho; sem `meio_chamada`, nada muda;
  - `_Pilar.chamadas_fora_dos_niveis`: a chamada em pé de cada barra da elevação que cruza (ou fica a menos de 1 mm de
    papel de) uma linha de nível escorrega ao longo da barra até o ponto mais perto do meio em que fica a 1 mm de toda
    linha; a largura é a dos traços da Romans (os algarismos passam da letra média de 0,8 da altura: 27,5 mm contra
    24 mm a 2 mm de altura); sem lugar que caiba, fica no meio. Barras que já não cruzavam não mudam;
  - `_Pilar.afastar_elevacao` leva o `meio_chamada` junto.
- Testes: `tests/test_pilar_l_u_chamadas.py::test_chamada_do_ultimo_lance_nao_cruza_o_nivel_do_topo` (2, 3 e 4 lances,
  último de 190 e de 260 cm): o `colisoes` do P.12d6c, agora também com a largura da Romans, e a distância de cada
  chamada em pé a cada nível ≥ meia largura + 1 mm. Falha no código antigo em 2, 3 e 4 lances com topo de 190.
  `colisoes` ganhou o parâmetro `largura` (padrão: o oráculo antigo, intacto).
- Capturas antes/depois em /mnt/project-files/estructo/pilares-l-u-chamadas/ret-3-lances-*.png.
- Pendência (fora do item): passar `colisoes` nos demais detalhes (vigas, blocos, sapatas).
