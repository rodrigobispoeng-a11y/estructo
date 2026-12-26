## 26/12/2026 — AS.3c: detalhe diferente de cada lado do apoio na biblioteca de ligações

Continuação da AS.3 e da AS.3b, com as ligações de vigas opostas diferentes da MET.29d.

- A ligação do projeto com um detalhe de cada lado do pilar, ou da viga de apoio, se guarda na biblioteca numa linha só, com as duas vigas e o apoio (D-3547).
- Em outra obra ela entra sozinha nas ligações sugeridas com as mesmas vigas opostas, cada viga com a chapa dela, em qualquer ordem, e volta a «A dimensionar».
- No 3D cada ligação recebe o lado da viga dela, quando a outra viga está do lado oposto (D-3548).
- A janela da biblioteca mostra os dois desenhos e os valores de cada viga.

Testes: `tests/test_biblioteca_dois_lados_as3c.py`. Capturas: `tools/bench/capturar_as3c.py`.

Tempo da busca no 3D, com 1.500 vigas no pavimento: 35 ms na nuvem, porque só se leem as peças perto do nó (lendo o edifício inteiro eram 3,4 s). Só ocorre quando a
biblioteca tem detalhe de duas vigas para os perfis da ligação.

O botão da biblioteca na ribbon da metálica, pendência da AS.3b, já está na main (IU.RM1b). Sem pendências.

Telas aprovadas pelo Eng. Rodrigo em 26/12/2026, pelas capturas do #2620.
