## 28/12/2026 — AS.11j e AS.11k: altura livre embaixo do terceiro lance e piso do patamar com força concentrada

- Escada de três lances: sai aviso quando o segundo patamar ou o terceiro lance cruza a menos de 2,10 m do piso do primeiro lance ou do primeiro patamar (D-4349). O caso comum é o lance do meio curto, com
  viradas em L e U para o mesmo lado. A escada continua sendo criada.
- Piso do patamar com 2,5 kN num quadrado de 20 cm: na grade, as barras embaixo dele; na chapa, a solução da placa em série (D-4446). Os valores de partida atendem.
- Testes: `tests/test_escada_dois_patamares_as11e.py` e `tests/test_escada_com_giro_as11.py`, com conta à mão e com a fórmula de Roark.

Pendência: as travessas e as vigas do patamar seguem só com a carga distribuída.
