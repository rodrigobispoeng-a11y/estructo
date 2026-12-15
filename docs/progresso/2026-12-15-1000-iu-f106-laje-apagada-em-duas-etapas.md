## 15/12/2026 — IU.F106: laje apagada em duas etapas

Continuação do IU.F105 (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas; ok visual das duas etapas em 15/12).

A laje apagada (Delete) também vai pelas duas etapas: no quadro do clique os itens dela e das cubetas
(`<laje>#cubeta:<k>`) saem de vista; logo depois do quadro, o redesenho de sempre. Desfazer o apagar (a laje volta)
e as lajes criadas ou alteradas sozinhas seguem o redesenho de sempre, porque a figura da laje não sai sozinha.

Medida (ui4d, OBRA-7, P50 até o 1º quadro): apagar laje TÉRREO 64 → 30 ms, LAZER 110 → 33 ms.

Conferência: o retrato do MS.2 depois da 2ª etapa é igual ao da planta desenhada inteira nas 3 obras (`valida_f105.py`
com o apagar como no programa, `propagar=True`). Achado à parte, sem as duas etapas também: na OBRA-3, Cobertura,
apagar uma viga com `propagar` deixa uma laje de contorno que não se triangula e a planta quebra no desenho dos vazios
(`planta.vazios` → `area_em_comum`). Fica na fila do HANDOFF.

Junto: `comandos.localizar` guarda o lugar (lista e índice) onde achou cada id e o confere no próximo uso antes da
busca inteira; os ids são únicos no edifício (conferido nas 3 obras reais e no edifício-modelo), então o lugar
conferido é o mesmo que a busca acharia. Um apagar viga do OBRA-7 LAZER fazia ~45 buscas, cada uma passando pelos ~500
documentos antes das plantas: `Historico.executar` 23 → 15 ms (Python puro, coleta desligada). Teste com a busca
inteira como oráculo depois de comandos, desfazer e refazer sorteados (`test_localizar_lugar_guardado_iu_f106.py`).
