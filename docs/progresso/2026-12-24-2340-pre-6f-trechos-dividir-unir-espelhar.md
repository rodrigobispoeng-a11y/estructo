## 24/12/2026 — PRE.6f: seção por trecho, desnível da ponta e carga em trecho ao dividir, unir e espelhar vigas

- **Dividir:** cada parte leva só as seções dos trechos dela, a viga inclinada para no desnível do ponto de corte e a carga em trecho é repartida. Antes as duas partes repetiam tudo da viga inteira.
- **Unir:** cada trecho mantém a seção, o desnível, o lugar em planta e a carga; antes a viga unida tomava os da que ficava. Fora da mesma reta inclinada, em níveis ou com peças diferentes, recusa e diz por quê.
- **Espelhar:** as seções, o desnível das pontas e as cargas em trecho trocam de ponta com a viga, também nas exceções por ocorrência.
- **Testes:** `tests/test_trechos_dividir_unir_pre6f.py`, pela geometria: o que existe em cada ponto da planta não muda.
- **Dúvida:** D-2927, com dois pontos abertos (edições de armadura e a excentricidade do trecho).
