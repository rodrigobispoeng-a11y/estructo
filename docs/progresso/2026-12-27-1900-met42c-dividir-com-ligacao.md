## 27/12/2026 — MET.42c: dividir, unir e cortar a peça com ligação

- Dividir, unir e cortar aceitam a peça com ligação ou solda: cada ligação fica no pedaço em que está (D-4402).
- A barra e a viga de altura variável se dividem e se unem; cada pedaço leva a altura do lugar.
- «Dividir perfil» e «Unir perfis» na barra Ajuste: no lugar clicado, em partes iguais, na outra peça ou no plano do SCU, com a prévia do corte.
- A viga de aço do pavimento não se dividia (o comando recusava b e h iguais aos de antes); agora divide. Unir vigas de perfis diferentes é recusado.
- Para a IA: `dividir_na_peca`; `dividir_viga` e `unir_vigas` seguem as mesmas regras.
- Das revisões: a solda entre perfis segue o contato dos eixos no espaço (cruzamento, ponta que chega ou trecho lado a lado), também com vigas e pilares do
  pavimento; o clique vale em viga de vários tramos; os grupos e as ligações dimensionadas acompanham.
- Fila: «Ajustar a ponta» pelo início desloca o enrijecedor junto (já era assim); dividir perfil curvo.

Testes: `tests/test_dividir_com_ligacao_met42c.py` (ida e volta com cada tipo de ligação) e `tests/test_dividir_e_unir_na_tela_met42c.py`. Saíram de
`tests/test_edicao_especial_iu_tm2.py` os dois testes que exigiam a recusa que este item tira. Capturas: `tools/bench/capturar_met42c.py`.

Ok visual do Eng. Rodrigo em 27/12/2026.
- 28/12, na junção com a D-4245: a peça que o espelho deixou com um eixo ao contrário (`viradas`, `trocadas`, `invertidas`) continua marcada em cada pedaço, e a
  emenda da peça que passou a começar pela outra ponta conta os dois pedaços de lá para cá. O recorte na ponta e a abertura guardam as medidas nos eixos de agora.
