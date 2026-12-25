## 24/12/2026 — AUD: laje treliçada em U com vigotas nas duas pernas

Achado na leitura a fundo das lajes (pedido do Eng. Rodrigo de 24/12).

- Quando a mesma linha de vigota cruza as duas pernas da laje em U, só a primeira perna recebia vigota: a outra saía sem vigota,
  sem armadura e sem aviso. Agora cada perna tem a sua (`recorte.retangulos_da_vigota`), com o trecho, o quadro e a quantidade.
- `esforcos.momentos` lê, em cada perna, só as barras da grelha dela: antes a perna curta levava o momento da comprida.
- No exemplo (pernas de 3 e 4 m sobre um trecho de 9 m): 12 vigotas antes, 19 agora. As vigotas do trecho comum não mudam, nem as da
  laje em L (mesmo resultado antes e depois).

**Testes:** `tests/test_trelicada_recortada_tr2.py` (oráculo à mão, vigota biapoiada em cada perna) e os 918 testes de treliçada,
recorte, nervurada e lajes.

**Recalcular:** lajes treliçadas em U (com reentrância) em que as vigotas correm de perna a perna.
