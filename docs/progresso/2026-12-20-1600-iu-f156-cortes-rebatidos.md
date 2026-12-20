## 20/12/2026 — IU.F156: cortes rebatidos da planta sem refazer as mesmas contas a cada comando

Frente do modelador, item 3 da fila do HANDOFF (o «depois» do TÉRREO). Medida na nuvem, OBRA-7 importada do TQS
(`tools.emitir_obra.importar`), janela real, `medir_modelador.py` com QUEM=1: no TÉRREO, ~30 % do «depois» era
`_desenhar_cortes` (13 cortes rebatidos locais + 5 do edifício), e dentro dele `secoes_do_pavimento` 6–8 ms e a união
das partes de cada seção no Qt ~5 ms, a cada redesenho.

**O que mudou:** `secoes_do_pavimento` recalculava, em cada corte, as assinaturas de todas as vigas e lajes do pavimento
para achar os prismas guardados. A parte dos prismas virou `prismas_do_pavimento` (o mesmo código, a mesma memória), e
a planta a chama uma vez por redesenho e passa o resultado a cada corte. A borda da seção rebatida (união, `simplified`,
pontas abertas) fica guardada na planta pelos pontos das partes e das pontas (`_borda_da_secao_rebatida`, até 512).
`retas_fora_dos_pilares` (importação) ficou como estava.

**Provas:** `tests/test_corte_rebatido_memo.py` confere também as seções com os prismas de uma vez contra a conta refeita
do zero, depois de cada mudança; `tests/test_cortes_planta_borda_f156.py`: a borda guardada igual, elemento a elemento, à
conta de antes escrita no teste. `tools/bench/igual_pintura.py` main × ramo no TÉRREO: 5 imagens iguais.

**Medida (nuvem, planta, A/B alternado × main, n=16, «depois» P50):** mover pilar 49/46 → 42/34, Ctrl+Z 36/36 → 30/26,
Ctrl+Y 36/37 → 31/31, mover viga 50/52 → 49/46, apagar viga 36/45 → 27/33, apagar laje 48/45 → 45/39 ms; total do 1º
quadro igual.

**Outras medidas desta rodada (sem mudança de código):** zoom com a planta toda no LAZER: ~25 ms de pintura na nuvem,
~108 mil elementos de caminho (textos 32 mil, faces das cubetas 26 mil); o custo é por traço, não por pixel (pintar em
faixas pelo recorte não divide o tempo; com a seleção pelo índice da cena divide, mas só com a cena em cada linha, e o
PySide prende o GIL no `drawPath`/`drawPicture`: 4 linhas 4× mais lentas). Gravar a cena num QPicture e tocar dá os
mesmos pixels e o mesmo tempo. Notebook: o 3D desenha na RTX 3070 (OpenGL 4.5 NVIDIA, aceleração ligada), 26–35 ms por
desenho; o VTK é pequeno no «depois».
