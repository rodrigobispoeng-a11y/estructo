# 2026-11-23 00:45 — Editar e verificar furo no editor de armaduras da viga

Pedidos do Eng. Rodrigo (23/11/2026): editar o furo depois de inserido (geometria, posição, formato, distância à face
superior ou inferior); botão «Verificar furo» (a seção remanescente resiste aos esforços da seção?); o furo não pode
interromper a armadura longitudinal; aviso quando o furo é inadequado.

- Ribbon do editor da viga, grupo «Viga»: Inserir furo, Editar furo, Verificar furo (um clique no furo).
- `viga_desenho.furo_do_retangulo` recusa o furo que corta a 1ª camada (c + φt + φ da maior bitola da face);
  `retangulo_do_furo` e `furo_no_ponto` acham o furo clicado na elevação.
- Editar: janela com formato, posição, largura, altura, referência (Topo/Eixo/Base) e distância; comando `alterar` no
  furo, detalhe refeito pelo cálculo.
- Verificar: `furos.relatorio` sobre a verificação existente (13.2.5.1 a) a d) e modelo de dois banzos), pelo
  processamento global das vigas; avisos explícitos de zona comprimida e de armadura interrompida.
- Ao inserir ou editar, furo que não atende abre o aviso com o relatório.
- Vista do documento: a recusa de um clique fica na barra (antes o pedido a apagava).
- Testes: `tests/test_furo_no_editor_viga.py` (banzos à mão: hs = hi = 15 cm, z = 35 cm; 1ª camada a 5,1 cm).
- Capturas: `ARM-furo-3-verificar.png`, `ARM-furo-4-editar.png`.
