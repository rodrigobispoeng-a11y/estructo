## 15/12/2026 — IU.F109: vigas vizinhas que só perdem o apoio refeitas na 2ª etapa

Continuação do IU.F108 (Eng. Rodrigo, 14/12/2026: comandos ≤ 50 ms; duas etapas aprovadas em 15/12).

No apagar viga com `propagar`, as vigas que tinham a apagada como apoio mudam só na lista `apoios`. Na 1ª etapa
(IU.F105) elas eram escondidas e redesenhadas sozinhas; como são compridas, sujavam faixas largas da tela. Agora ficam
como estão no 1º quadro e se refazem na 2ª etapa, com o resto da planta (como as lajes ajustadas). A planta final é a
mesma.

Medida (ui4d, nuvem, OBRA-7 LAZER, P50, ramo × IU.F107 na mesma rodada): apagar viga, pintura do 1º quadro 38 → 22 ms;
1º quadro 94 → 69 ms (com o IU.F108).

Muda o 1º quadro (vizinhas um instante como antes): captura `docs/capturas/IU.F109-apagar-viga-1o-quadro.png`
(antes | 1º quadro | final; em cima hoje, embaixo a proposta). No 1º quadro de hoje aparecem retângulos pretos onde as
vizinhas saíam; na proposta não. Aguarda o ok visual do Eng. Rodrigo.

Teste: `tests/test_vizinhas_na_2a_etapa_iu_f109.py` (itens das vizinhas os mesmos no 1º quadro; planta final igual à
desenhada inteira).
