## 06/12/2026 — T.10f restos da fôrma do aceite

- Ramo do #929 com a main mesclada no PR #996 (rascunho), que o substitui.
- Diagnóstico das 38 diferenças que sobravam (11 causas) e correções, todas com teste sintético em
  `tests/test_tqs_forma_t10f_restos.py`:
  - D-1210 (decidida pelo Eng. Rodrigo): no recorte pelo pilar some a faixa de viga de até 5 mm junto à face dele; o
    encaixe da abertura fica em 1 mm (a face da viga continua reta);
  - espinho do Clipper na junção de trechos com EXC (`planta._sem_espinhos`);
  - a linha da ponta da viga apoiada em pilar fica mesmo sobre a face de outra viga de mesmo fundo
    (`planta._pontas_nos_pilares`);
  - o tracejado da viga invertida não passa por cima da face vista de outra viga;
  - «VIGAINV» e «VAZIOS» do DXF são os níveis 201 e 241; pilar com variação de seção na planta: a seção de cima no
    241 e a parte que morre no PILMOR, e a seção de baixo também corta a viga; lance retangular de pilar poligonal
    escrito b/h;
  - D-1211 (hipótese): COMPAT com título numérico vira «PC» + centena das vigas + nn na conferência;
  - título da sapata pela seção escrita abaixo dele; desnível da laje na linha do nome.
- Medido no notebook (commit 8ec2eb76): fôrma OBRA-1 11 → 2, OBRA-2 11 → 0, OBRA-3 16 → 9; posições 106/106,
  168/169, 124/124. Sobram: OBRA-1 V106 1 cm (J.15e mantido, escolha do Eng. Rodrigo) e L102 (a conferir no
  Modelador do TQS); OBRA-3 VP101/V901 (fôrma do TQS anterior ao modelo).
- Pendente: ok visual das capturas, cotas, aceite final.
