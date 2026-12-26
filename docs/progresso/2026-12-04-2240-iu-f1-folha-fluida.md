## 04/12/2026 — IU.F1 Folha de fôrmas fluida (zoom, arraste e abertura)

- Pedido do Eng. Rodrigo: lentidão na janela de emissão com a folha de fôrmas aberta; «até pra dar zoom e arrastar a
  tela, a lentidão torna inoperável».
- Medida no arquivo dele (edifício-modelo de 04/12, 12 MB): a folha tinha 293.810 itens do Qt; abrir a folha 23,4 s,
  cada passo de zoom até 1,9 s. Causa: as 10 linhas de nível pontilhadas do corte esquemático (DOT com escala 0,02,
  feita para metros) iam a mm sem levar a escala do tipo de linha; cada linha virava ~29 mil pontos, e o fundo do ezdxf
  punha um item do Qt por traço. No papel o pontilhado saía quase cheio.
- Correção: `planta_folha.em_mm` multiplica a escala do tipo de linha pelo fator; `desenho_vista._fundo` junta os
  traços de cada linha num caminho só (mesma caneta). Depois: abrir a folha 0,8 s, zoom 7 a 50 ms, 1.201 itens.
- Abrir o projeto: a malha 3D das lajes com furos gastava 3,8 s na ponte até o furo; os pares passam a ser testados do
  mais curto para o mais longo (mesmo par escolhido, teste contra a varredura completa original em 1.185 casos, 785
  deles do edifício-modelo).
- Muda o desenho: a pedido do Eng. Rodrigo (04/12, «deixe as linhas tracejadas, como na referência»), as linhas de
  nível do corte passam a tracejadas (tipo NIVEL, traço e vão de 0,8 da altura do texto: 1,6 mm com o texto de 2 mm
  impressos), na folha e no PDF. Antes: DOT, quase cheio no papel.
  Folhas já geradas guardam o corte antigo até «Gerar detalhamento» ou a emissão refazer o corte; ficam rápidas mesmo
  assim (traços num caminho só).
- Teste: `tests/test_fluidez_folha_04_12.py`. Captura: `docs/capturas/iu-f1-corte-antes-depois.png`.
- Pendências: IU.F2 a IU.F4 no ROADMAP.
