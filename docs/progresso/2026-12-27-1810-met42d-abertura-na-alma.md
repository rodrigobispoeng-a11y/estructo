## 27/12/2026 — MET.42d: abertura na alma do perfil

- «Abertura na alma» na barra Ajuste: redonda ou retangular com os cantos arredondados, uma ou várias num espaçamento. Aparece sob o cursor e entra no ponto
  clicado; o clique numa que já existe a abre para mudar (D-4403).
- Vai para o 3D, a ficha da peça (posição na cadeia de cotas e a chamada), a marca, o CNC (contorno de dentro) e o Tekla (corte com os cantos em arco).
- Acompanha a peça ao mover, espelhar, dividir e unir.
- Para a IA: `abrir_na_alma`.
- Da revisão: o corte ou a chapa que entra depois faz a abertura se conferir de novo; o clique escolhe a abertura que está embaixo do cursor; duas vigas em U
  espelhadas (com abertura, recorte ou furo fora do meio) saíam com a mesma marca, e agora são duas.
- A resistência na seção da abertura não é calculada; o painel avisa.
- Fila: verificar o perfil na seção da abertura; abertura no pilar do pavimento e no perfil de altura variável; conferir o corte no Tekla.

- Na junção com a main: no conjunto metálico, `aberturas` já é a do piso (AS.6e); as da alma chamam-se `vazios` nas ligações e nos conjuntos. Na ficha da chapa, o
  canto redondo se cota no vértice (MET.42b) e o arco maior, pelas pontas e o raio (AS.6e).

Testes: `tests/test_abertura_na_alma_met42d.py` e, na tela, `tests/test_ajuste_na_tela_met34.py`. Capturas: `tools/bench/capturar_met42d.py`.

Ok visual do Eng. Rodrigo em 27/12/2026.
