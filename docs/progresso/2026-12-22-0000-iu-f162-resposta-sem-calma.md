## 22/12/2026 — IU.F162: o recorte e as malhas do comando não esperam a calma da entrada

Frente do modelador (continuação do IU.F161). Medida no notebook (OBRA-7 importada, LAZER; antes do F160 × F160 ×
F161): o F161 baixou a CPU do recorte de 31 para 16 ms (apagar viga 31 → 8), mas o 3D continuou chegando à tela
~270–300 ms depois do comando nas três versões, com total e «depois» iguais: o tempo era espera, não conta.

**Causa:** a linha de fundo do recorte e a das malhas chamam `ceder()`, que espera `CALMA_ENTRADA_S` (250 ms) depois de
cada tecla ou clique (IU.F117). A calma foi feita para as contas longas (preparo das folhas por minutos) que tiravam a
vez do clique seguinte; o recorte de um comando leva poucos milissegundos e é o que o engenheiro espera ver.

**O que mudou:** `prioridade.resposta_do_comando(funcao, ...)` roda a conta marcada como resposta do comando; os
`ceder()` dela não esperam a calma, mas seguem cedendo à tela num bloco de verdade (a 2ª etapa da planta, uma pintura).
Marcados: o recorte da edição (`Cena3D.iniciar_recorte`) e as malhas quando há até 16 lotes à espera
(`RendererVTK.iniciar_malhas`, o mesmo limite do IU.F159). A montagem da cena, as malhas de abrir o 3D, o preparo das
folhas e as miniaturas seguem com a calma. `ESTRUCTO_RESPOSTA_SEM_CALMA=0` volta ao de antes. Desenho igual.

**Medida (nuvem, `medir_modelador.py FUNDO3D=1`, A = variável 0 × B = 1, A/B/A/B, n=8, OBRA-7 LAZER):** 3D na tela
depois do comando (o último entre recorte e malhas) mover pilar 361–490 → 228–282 ms, mover viga 286–324 → 219–250,
apagar laje 275–278 → 149–203; o apagar viga oscila nas duas (recorte juntado com o do desfazer anterior). Total e
«depois» iguais ou menores. O recorte ainda começa 120–180 ms depois do comando: a diferença do 3D espera o quadro da
planta (IU.F145) e a 2ª etapa dela; é o que sobra.

**Provas:** `tests/test_resposta_do_comando_iu_f162.py` (pelo relógio: a resposta não espera a calma, a conta longa
espera, as duas cedem à tela ocupada, a variável desliga; a cena manda só o recorte da edição como resposta, não o da
montagem). `tests/test_calma_da_entrada_iu_f117.py` passa.

**Pendência:** medida no notebook.
