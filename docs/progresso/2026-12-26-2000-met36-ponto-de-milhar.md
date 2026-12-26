## 26/12/2026 — MET.36: o ponto de milhar na cota digitada

- No desenho da ligação, a cota de 1.000 mm ou mais abria como «1.200», e Enter lia 1,2 mm: a chapa mudava, ou a ligação era recusada. O campo abre sem o ponto, e a leitura
  é a do resto do programa (`unidades.ler_numero`): «1.300,5» vale 1.300,5; «1.300», que poderia ser 1,3, pede para escrever de outro modo.

Teste: `tests/test_cota_de_mil_ou_mais_met36.py`.
