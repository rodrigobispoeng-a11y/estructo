## 26/12/2026 — Revisão das telas: avisos na unidade da tela

Com a tela em tf, parte dos avisos saía em kN, sem passar pela conversão que as calculadoras já usam (AB.5):

- os avisos de cada elemento nas janelas Resultados de pilares, vigas, sapatas e blocos (só os gerais eram convertidos);
- a Central de avisos, e os avisos das janelas de cálculo do muro e da sapata, do bloco flexível e do visualizador do bloco.

`textos_tela.nas_unidades_da_tela` também passa a ler o número com ponto decimal («Ni = 245.2 kN»), como parte do núcleo escreve: antes ele
ficava em kN. Com três casas e sem vírgula («1.500 kN»), que pode ser 1,5 ou 1500, o texto fica como veio; antes a janela parava com erro.

A janela Resultados das vigas não mostrava os avisos gerais do processamento da grelha; agora mostra, como a dos pilares.

Testes: `tests/test_avisos_na_unidade_da_tela.py` (oráculo à mão, 1 tf = 9,80665 kN). Nenhum cálculo mexido.
