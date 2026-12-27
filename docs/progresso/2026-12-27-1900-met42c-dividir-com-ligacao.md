## 27/12/2026 — MET.42c: dividir, unir e cortar a peça com ligação

- Dividir, unir, cortar e ajustar a ponta aceitam a peça com ligação ou solda: cada ligação fica no pedaço em que está (D-4402).
- A barra e a viga de altura variável se dividem e se unem; cada pedaço leva a altura do lugar.
- «Dividir perfil» e «Unir perfis» na barra Ajuste: no lugar clicado, em partes iguais, na outra peça ou no plano do SCU, com a prévia do corte.
- A viga de aço do pavimento não se dividia (o comando recusava b e h iguais aos de antes); agora divide. Unir vigas de perfis diferentes é recusado.
- Para a IA: `dividir_na_peca`; `dividir_viga` e `unir_vigas` seguem as mesmas regras.

Testes: `tests/test_dividir_com_ligacao_met42c.py` (ida e volta com cada tipo de ligação) e `tests/test_dividir_e_unir_na_tela_met42c.py`. Saíram de
`tests/test_edicao_especial_iu_tm2.py` os dois testes que exigiam a recusa que este item tira. Capturas: `tools/bench/capturar_met42c.py`.

Pendente: ok visual do Eng. Rodrigo.
