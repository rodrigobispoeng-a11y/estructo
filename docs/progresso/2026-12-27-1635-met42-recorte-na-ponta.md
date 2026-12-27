## 27/12/2026 — MET.42: recorte na ponta do perfil e corte no SCU

- «Recorte na ponta», na barra Ajuste: encurta ou estica, inclina o corte na altura e na largura e tira o dente das mesas, com raio, sem depender de outra
  peça. O clique diz a ponta; a que já tem recorte se abre para mudar (D-4400).
- «Cortar no SCU» corta os perfis no plano do SCU, também inclinado.
- A viga que atravessa o apoio para na face da alma dos dois lados: perdia 4,2 mm a mais, e podia sobrar um toco.
- No espelho, o recorte da ponta, e na barra também o enrijecedor inclinado ou de um lado só, se refazem no mesmo lugar.
- A ficha do U desenha a borda do recorte na alma, nas costas do perfil.
- Para a IA: `recortar_a_ponta` e `cortar_no_plano`.

Testes: `tests/test_recorte_na_ponta_met42.py`, com contas à mão, e mais casos nos da MET.34. Capturas: `tools/bench/capturar_met42.py`.

Ok visual do Eng. Rodrigo em 27/12/2026.
