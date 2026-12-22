## 14/12/2026 — PL.1: planta quebrada depois de apagar viga (painel com «ponte»)

Defeito achado pela frente do modelador (HANDOFF, seção B): na OBRA-3, pavimento de cobertura, depois de mover alguns
pilares e apagar uma viga como o programa faz (`cm.apagar(..., propagar=True)` + `ajustar_lajes`), todo redesenho da
planta quebrava em `planta.vazios` → `area_em_comum` → `triangular` («polígono não triangulável»).

Causa: não era o contorno de uma laje, e sim um PAINEL de `planta.paineis`. Apagada a viga, o grupo de painéis da
esquerda ficou ligado ao resto só por um trecho de viga (y = 2,51, de x = 1,59 a 2,87) cujos dois lados eram a mesma
face. A volta da face passava por esse trecho duas vezes (ida e volta) e o contorno saía com um lado de largura nula,
que o corte de orelhas recusa.

O que mudou:
- `planta._paineis_dos_eixos`: depois de tirar os balanços, tira também as pontes (aresta com a mesma face dos dois
  lados) e refaz as faces até não sobrar ponte. O grupo ligado pela ponte vira ilha, que a face de fora contorna sem
  furo, exatamente como a ilha que já vinha solta. Sem ponte o resultado é o de antes: conferido nos 66 pavimentos das
  10 obras reais de emissão, painéis idênticos aos da main.
- `planta.area_em_comum` usa `triangular_robusto` (o polígono simples sai bit a bit igual; o recusado sai pelos
  trapézios): o redesenho não quebra mesmo que um contorno chegue ruim.
- `tools/bench/apagar_vigas_paineis.py`: a sequência da validação do IU.F105 sem tela, conferindo painéis, lajes e
  `vazios` a cada comando. Main: 4 falhas na OBRA-3; com a correção, 0 falhas em 546 comandos nas 10 obras reais de emissão.

Testes: `tests/test_paineis_ponte_apagar_viga.py` (ilha com ponte × ilha solta e divisória com áreas à mão; contorno de
lado nulo da obra real contra a área de Gauss; eixos da obra real). Arquivos de planta, lajes, comandos, contorno,
painéis e vazios: 1.332 verdes.

A planta desenhada não muda (só deixa de quebrar no caso da ponte): sem ok visual.
