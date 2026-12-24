## 24/12/2026 — SE.6b2: tubulão na interação solo-estrutura

- **O que mudou:** com as molas das fundações no pórtico, o tubulão entra como fuste apoiado em molas horizontais, com o CRV da base no fundo e sem atrito
  lateral. Sem sondagem, fica a base dos critérios, com aviso.
- **Modelo conjunto:** cada tubulão tem a carga no fundo por combinação e modelo de molas, a tensão e a parte comprimida da base, o recalque e a
  armadura do fuste. O peso dele entra no coeficiente do peso próprio (D-2844).
- **Na tela e no relatório:** aba «Tubulões» na janela da interação, com diagramas, armadura, tensões e memória do CRV e da tensão admissível; síntese e
  uma seção por tubulão no PDF; tubulão no pórtico com a fundação. No detalhamento, os avisos dele só saem quando há também bloco sobre estacas,
  até a SE.6c.
- **Conferido:** rigidez, peso, carga no fundo e tensão à mão nos testes (`test_tubulao_interacao_se6b2.py`).
- **Revisão independente:** aprovado; o fuste que não se dimensiona passou a aparecer como «Não atende» na janela, e a bacia diz que os tubulões estão fora.
- **Pendências:** a bacia das bases junto com a das estacas é a SE.10; armadura na prancha e quantitativo, SE.6c.
- **Capturas:** `docs/capturas/SE.6b2-*.png`. Roteiro: `tools/bench/capturar_se6b2.py`.
