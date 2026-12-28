## 27/12/2026 — AS.11a: escada metálica em L e em U

- `estructo/modelo/macros_escada_giro.py` (novo): macro «Escada em L ou U», com dois lances da escada reta e o patamar de vigas U, travessas e quatro pilaretes. Botão ao lado de «Escada metálica».
- `estructo/modelo/macros_escada.py`: o lance pode começar numa viga (`partida`), com a ligação do topo virada; `escadas_retas` entrega os lances a quem já tratava a escada reta.
- `estructo/aco/patamar_da_escada.py` (novo): piso, soldas do quadro, tampa, placa do pé e chumbadores dos pilaretes, com as forças do pórtico.
- Depois da revisão: travessas engastadas e canto rígido (a tampa solda nas duas vigas), com conta da solda, da alma do U e do alto do pilarete; a marca do piso deixou de valer no patamar; chumbador de
  3/8" sai «não verificado»; ligação do degrau que sai da viga conferida.
- `estructo/modelo/macros_guarda_corpo.py` e `estructo/aco/guarda_corpo_no_portico.py`: guarda-corpo por cima do piso do patamar, com o corrimão contínuo, e a força dele até o pé dos pilaretes.
- Dúvidas D-4340 a D-4342. Teste: `tests/test_escada_com_giro_as11.py`. Capturas: `tools/bench/capturar_as11.py`.
- Pendências: piso do patamar com força concentrada. O chumbador do pé, do lado de quem sobe, encosta na longarina inclinada (até 3 mm), como já acontecia na escada reta; vai com a AS.11d.
