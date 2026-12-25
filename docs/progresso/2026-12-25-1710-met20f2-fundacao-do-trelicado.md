## 25/12/2026 — MET.20f2: sapata e bloco sob o pilar treliçado metálico

- O pilar treliçado entra nas fundações como um pilar só (D-3146): sapata, bloco e tubulão são lançados com as mesmas ferramentas, com um clique em qualquer
  banzo na planta. A reação é a soma das reações dos banzos no centro do pilar.
- Planta com as seções dos banzos e o nome do pilar; planta de cargas, tabela de cargas e locação das estacas com ele.
- Copiar o pilar com a fundação religa as cópias; apagar o pilar, ou diminuir as repetições da macro, solta a fundação, com desfazer.
- A viga que chega ao banzo deixa de ser acusada de solta (C-04), o que parava o processamento.
- A grelha do pavimento apoia a viga e a laje no pilar treliçado; antes a planta parava como mecanismo.
- O bloco sob pilar de aço tracionado pelo vento é detalhado, com aviso sobre os chumbadores; antes era recusado por falta das barras do pilar.
- Detalhe da sapata e do bloco sob pilar metálico com a seção real dos perfis e sem arranques, a pedido do Eng. Rodrigo; sob pilar de concreto nada muda.
- Conferido à mão (peso, carga excêntrica) e pelo equilíbrio das dez bases de um galpão com vento. Teste: `tests/test_fundacao_trelicado_met20f2.py`.
- Sem pilar treliçado, a lista de pilares das fundações é a própria do edifício: nada muda no concreto.
