## 26/12/2026 — AS.10f: parede do pilar em tubo ou U e torção dos perfis que seguram a escada marinheiro

- Torção: linha «Torção com flexão» nos perfis que seguram a escada e nos vizinhos, por um limite que vale com qualquer apoio nas pontas (D-3813).
- Parede do pilar em tubo quadrado ou retangular e em U sob a travessa, e a solda da travessa no U (D-3814). As fórmulas do tubo batem com um exemplo resolvido publicado.
- Efeito: a longarina Ue fina com a escada presa na mesa deixa de passar.
- Os avisos da torção e da parede ficam só onde não há conta.
- Revisão em três rodadas. A 1ª achou a flexão plástica somada ao bimomento elástico e a tensão do pilar fora da parede em U; a 2ª, o bimomento fora dessa tensão. Tudo corrigido.
- Avisos novos: a torção nas ligações rotuladas ou sem conta das pontas e o giro que a escada impõe à viga de alma de frente (perto de 9 % da resistência).
- Em `test_escada_marinheiro_apoio_as10c.py` o salto da torção passou a contar do centro de torção, e não do eixo: mudou o ponto de referência.
