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

Junção com a main (26/12/2026, depois do #2482): a folga dos furos que a main passou a exigir vale também na ligação montada à mão, com o furo do
diâmetro de cada grupo; a lista guarda a altura da chapa inclinada; e a cantoneira de ligação da MET.28d, que é um pedaço de perfil, continua cantoneira
no modelo guardado (oráculo: a própria macro no outro nó). Passaram os testes de ligações, macros e estrutura metálica; a suíte inteira fica com o lote.

Segunda junção (27/12/2026, depois do #2472): a chapa montada à mão guarda também dobras, chanfros, furos oblongos, grade e barra chata; o recorte das mesas leva o
raio; o detalhe da biblioteca entra sozinho também em «Ligar peças», no enrijecedor posto com um clique e com a alça arrastada valem os valores do usuário; e o nó
de treliça se guarda só como detalhe do 3D (D-3549).

**Junção de 27/12 (tarde).** A main trouxe a chapa de reforço da alma (MET.25j) e a borda em bisel (MET.25m). As duas entram na biblioteca: a ligação montada guarda o bisel da chapa, e no lugar espelhado ele troca de face com ela.
