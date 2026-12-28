## 26/12/2026 — MET.20s: sapata de divisa afastada da face do pilar metálico

- `Sapata.lado_divisa` guarda o lado da divisa da sapata afastada; o afastamento é o do contorno. Vazio, a sapata está na face do pilar, como antes.
- `sapatas.afastamento_da_divisa`: o que a placa de base pede (D-3557), só na sapata de divisa sob pilar metálico. Lançar, editar e o comando `criar_sapata` usam a mesma função.
- A janela da sapata mostra «Afastar o que a placa de base pede» e «Afastamento» só quando há pilar metálico e o tipo é Divisa.
- `do_modelo.dados_da_viga_alavanca` aceita f > 0 sob P1 metálico com a divisa no lado oposto ao da viga.
- Espelhar troca o lado junto com o contorno.
- Testes: 19 novos, com as medidas contadas à mão; 3.008 vizinhos passaram, 12 pulados. Capturas por `tools/bench/capturar_met20s.py`.

Revisão independente: reprovada uma vez (o lado da divisa se perdia quando o pilar virava concreto); corrigido, com teste nos quatro lados. A conta da viga
alavanca com f de 0 a 0,50 m conferiu com a integração do revisor.

Pendências: MET.20q e MET.20r. Comportamento antigo, fora deste item: a sapata de divisa sob pilar de concreto cuja seção muda de largura é lida como divisa à
esquerda ao editar.
