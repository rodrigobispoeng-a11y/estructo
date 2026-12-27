## 27/12/2026 — MET.25o: viga sem mísula na alma do pilar

- A aba «Soldas» confere a alma do pilar também na viga soldada direto nela: flexão, punção e, havendo enrijecedor por trás, a chapa e as soldas dele (D-4003). Antes só o cordão era
  conferido, por igual, o que não era a favor da segurança.
- Sem enrijecedor, a solda e a mesa da viga contam só a largura efetiva; na viga com mísula, isso vale para a mesa oposta a ela.
- A solda de penetração total na alma do pilar passa a ter a alma e a mesa conferidas.
- O enrijecedor atrás da alma diz em que solda a força dele se confere.

Revisão independente: reprovada na 1ª rodada. Corrigidos, com teste: a força da diagonal presa na ponta da viga sumia da alma e da mesa; a conta entrava também na viga apoiada no topo do
pilar ou nas mesas dele; a viga de tubo do outro lado era ignorada calada; a viga longe, fora do pórtico, impedia a verificação; o viés em planta engrossava a mesa; e o enrijecedor com a
viga fora do meio da alma contava metade da força em cada mesa do pilar. Na 2ª, com teste: a diagonal na viga com mísula e a viga oposta unida por
chapa saíam da alma, e o tubo do outro lado ainda sumia por chapa ou só com força normal. Os casos do revisor foram repetidos depois e dão os valores esperados.

Testes: `tests/test_viga_na_alma_met25o.py`, com as contas à mão. Capturas: `tools/bench/capturar_met25o.py`.

Pendências: a viga ligada na alma do pilar por chapa de topo, com ou sem mísula; a parede do pilar de tubo.

Tela aprovada pelo Eng. Rodrigo.
