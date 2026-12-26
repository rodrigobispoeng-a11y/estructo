## 26/12/2026 — AS.9f Laje de steel deck: carga nas vigas e dimensionamento

- A área horizontal de steel deck, telha ou painel leva às vigas e barras de apoio o peso dela, o revestimento e a sobrecarga (D-3675), na grelha, no
  pórtico, no somatório e nas assinaturas. A carga sai do modelo de agora e não se grava nas vigas.
- Fôrma na concretagem: viga contínua nos apoios e escoras, com a sequência de concretagem, empoçamento, momento, cortante, reações e flecha (D-3677).
- Laje mista em serviço: momento, cisalhamento longitudinal por m e k ou pela tabela do fabricante, cortante vertical, flecha e tela mínima (D-3678).
- Janela «Laje de steel deck» (Aço na ribbon e botão no painel da macro), com o catálogo do fabricante editável, importação por CSV e desfazer (D-3676).
  O que falta no catálogo sai «não verificado». Resultado também na Central e no relatório «Perfis de aço».
- Oráculos: soluções exatas de viga contínua, contas à mão, exemplo resolvido de TCC (UniEVANGÉLICA, 2018) e de artigo do CILAMCE 2019.
- Testes: `tests/test_laje_steel_deck_as9f.py`. Capturas: `docs/capturas/AS.9f-*.png` (`tools/bench/capturar_as9f.py`).
- Revisão independente: reprovou a grelha de um andar repetido usada com a carga noutro lugar e a viga em outra cota contada como apoio. Corrigidos, com a
  viga oblíqua, a ponta de poucos centímetros, a macro inválida e a área gravada antes, cada um com teste; a verificação com escoras ficou 40 vezes mais rápida.

Pendências: catálogo da Metform para conferir as propriedades e preencher m, k e as tabelas; viga mista com conectores (AS.9g).
