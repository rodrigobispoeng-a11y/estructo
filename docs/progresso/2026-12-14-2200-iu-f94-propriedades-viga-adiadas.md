## 14/12/2026 — IU.F94: propriedades da viga como no TQS, seleção sem repintar tudo

Pedido do Eng. Rodrigo (14/12/2026, 16h13–16h19 UTC, com uma tela do TQS): no TQS, ao mudar a largura de uma viga
pelas propriedades, a viga nova aparece na hora e a planta inteira só se atualiza com o zoom, o arrasto ou a troca de
pavimento. Grip, propriedades de pilar, lançar, copiar e apagar continuam atualizando a planta na hora (decisões dele
na mesma conversa).

O que mudou:
- `RedesenhoAdiadoMixin._aplicar_adiado_viga`: diferença só de vigas do pavimento, com mudança só em seção, nome,
  excentricidade, alinhamento ou mesa (`CAMPOS_DA_VIGA_ADIADOS`). A viga nova é desenhada sozinha
  (`planta._figuras_vigas` de um pavimento só com ela, sem recortes nos pilares e nos encontros); os itens da antiga se
  escondem e o contorno dela fica pontilhado (os mesmos `fantasmas` do Mover). Os itens novos saem com os pontilhados no
  redesenho inteiro; a viga fica marcada como suja nas partes. A mesma viga de novo antes do zoom (desfazer) e
  qualquer outra mudança seguem o redesenho de sempre.
- Depois de um comando adiado (Mover do IU.F87 ou propriedades da viga) a assinatura do estilo da seleção é posta em
  dia: a janela reaplica a seleção a cada comando, e a lista nova de figuras forçava a pintura do estilo de todos os
  itens (~2.300 no TÉRREO da OBRA-7, ~300 ms na nuvem lenta). Só a viga nova toma o estilo.
- `_estilo_selecao_em_passos`: as cores da planta lidas uma vez (eram recalculadas por desenho de texto).

Medida (OBRA-7, 04-TÉRREO, nuvem, 12 vigas cada, P50): planta.aplicar 90–170 → 5–7 ms; o comando inteiro (do OK ao
fim do domínio) 211–226 → 73–76 ms. O resto até o quadro na nuvem é o 3D do navegador (aplicar 100 ms e o Render do
VTK por software, ~320 ms; no notebook a placa desenha).

Testes: `tests/test_propriedades_viga_adiadas_iu_f94.py` (viga nova na hora, antiga pontilhada, resto intacto; zoom =
figuras do zero; desfazer e traçado pelo redesenho de sempre; estilo parcial = estilo inteiro).
Captura: `capturas-desempenho/iu-f94-viga-propriedades.png` (antes, OK, depois do zoom).

AGUARDA VALIDAÇÃO: ok visual do Eng. Rodrigo para a viga nova sozinha e a antiga pontilhada até o zoom.
