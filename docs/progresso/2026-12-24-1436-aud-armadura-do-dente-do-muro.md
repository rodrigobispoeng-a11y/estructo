## 24/12/2026 — AUD: armadura do dente do muro

Revisão linha a linha dos muros (pedido do Eng. Rodrigo de 24/12/2026).

- O muro com dente saía da prancha sem armadura no dente: o MuroCalc espera que o usuário informe Ø e espaçamento, e o
  Estructo não tem esse campo (D-270, a armadura vem do dimensionamento). `dimensionamento.estribo_do_dente` escolhe o estribo
  pela flexão do dente que o motor já calculava, com as bitolas do escritório, a ancoragem na altura da base e
  preferência pelo mesmo passo do U de baixo (até 10 % de área a mais).
- Desenho: com o dente sob o fuste, o croqui do estribo caía em cima da base; agora fica à direita dela.
- Testes: conta à mão em `test_muro_dente_armadura.py`. Captura: `docs/capturas/AUD-dente-do-muro.png`.
- Ajuste pedido pelo Eng. Rodrigo (24/12/2026): sem linha separando o dente da base. `modelo.muros.contorno_secao` dá um
  contorno só na forma, na armação, no detalhe recusado e no 3D; área e volume não mudam.
- Outro ajuste dele: sem a segunda fileira de cotas embaixo (ponta, fuste, talão) quando a do dente e a espessura do topo já dão
  essas medidas; com o dente longe do fuste ou o fuste de espessura variável ela fica.
- Visual aprovado pelo Eng. Rodrigo em 24/12/2026, com os dois ajustes.
