## 08/12/2026 — G14V.12b: «Carregando as pranchas…» na aba Pranchas

- Conferido no site real (estructocalc-site#10 no ar): ao abrir a aba «Pranchas» de um viewer com senha, aparecia por
  um instante «Nenhuma prancha neste arquivo.» antes do pedido da senha (o site leva um tempo para responder).
- Agora a aba mostra «Carregando as pranchas…» e esvazia a lista enquanto espera; depois vem a senha ou a lista.
- Teste: tests/test_viewer_pranchas_login.py.
