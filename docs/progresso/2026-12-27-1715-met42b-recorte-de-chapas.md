## 27/12/2026 — MET.42b: recorte de chapas e o lado da chapa no encontro

- «Recortar chapa», na barra Chapas: retângulo, círculo ou em volta de outra peça, com folga e raio nos cantos. No meio da chapa, abre um vazio (D-4401).
- «Encontro de chapa»: leva um lado à face de outra peça, em bisel ou no esquadro, ou fecha duas chapas em meia-esquadria.
- `ChapaMetalica.aberturas`: no corpo, no peso, no contato, na marca, na ficha e no arquivo de corte. Dividir, juntar, copiar e «Fechar furos» as levam em conta.
- A ficha cota o canto redondo pelo vértice, com a chamada do raio; antes cotava cada corda do arco.
- Dividir, juntar ou ampliar uma chapa com bisel perdia a troca do número do lado; agora o bisel acompanha.
- Para a IA: `recortar_chapa`, `recortar_chapa_em_volta` e `levar_chapa_ao_encontro`.
- Da revisão: a solda e a distância do parafuso à borda contam a abertura, a chapa com bisel e abertura mantém o vazio e o raio não apaga braço estreito.
- Na ficha, a chamada do bisel vai para dentro da chapa, longe das cotas.

Testes: `tests/test_recorte_de_chapas_met42b.py` e `tests/test_recorte_de_chapas_na_tela_met42b.py`, com contas à mão. Capturas:
`tools/bench/capturar_met42b.py`.

Ok visual do Eng. Rodrigo em 27/12/2026.
