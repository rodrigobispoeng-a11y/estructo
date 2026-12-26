## 26/12/2026 — AUD: terças, contraventamento, correntes e mãos-francesas seguem as tesouras

Achado na leitura linha a linha de `modelo/conjuntos_metalicos.py`: as macros se apoiam nas barras da primeira tesoura. Ao mudar só o número
ou o afastamento das repetições, essa tesoura não mudava, e as terças, o contraventamento da cobertura, as correntes e as mãos-francesas
ficavam nos pórticos antigos (com o passo de 5 para 4 m, terças fora das tesouras).

- Elas passam a se refazer quando as barras que recebem terça mudam de lugar em qualquer repetição.
- De uma para várias repetições, e na volta, as barras da primeira continuam as mesmas, com as ligações delas; a terça de um para vários vãos também.
- A recusa diz qual macro não pôde ser refeita: voltar a uma tesoura só com as terças lançadas, ou tirar um vão que o contraventamento tem na
  lista «Escolher». Mude ou apague essa macro antes.
- Limite: só acompanha a tesoura a macro que se apoia em barras dela. Com duas tesouras lançadas à parte, as terças seguem só a que lhes serve de base.

Conferir o lançamento: galpão feito por macros em que o número ou o afastamento das tesouras foi mudado depois das terças. Reaplicar as terças
e o contraventamento nele corrige.

Testes: `tests/test_macros_metalicas_met20e.py`, com a posição de cada pórtico à mão.
