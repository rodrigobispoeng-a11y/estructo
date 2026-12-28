## 28/12/2026 — AS.11l: força concentrada de 2,5 kN no quadro do patamar

- As travessas, as vigas, os pilaretes e as ligações do patamar da escada em L e em U passam a ser verificados também com os 2,5 kN, no lugar da variável distribuída do patamar (D-4448).
- Com os valores de partida, a travessa mais solicitada vai de 0,23 a 0,46; continua atendendo.
- Testes: `tests/test_concentrada_no_patamar_as11l.py`, com o momento da travessa e a força nas pontas por estática.

Pendências: longarinas dos lances e peças do edifício que recebem o patamar, só com a distribuída; troca de perfis sem esta verificação (AS.11m).
