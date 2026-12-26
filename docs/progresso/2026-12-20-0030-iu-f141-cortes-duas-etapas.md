## 20/12/2026 — IU.F141: planta com cortes também em duas etapas

Frente do modelador, medição no notebook pedida ao reabrir as frentes (19/12). No notebook, com a OBRA-7 importada do
TQS pela mesma importação da emissão, os comandos que mudam o modelo levavam 115–290 ms até o 1º quadro, contra 11–75 ms
na nuvem. A causa não era o Windows: a obra importada traz os cortes rebatidos do TQS (tipo «local», `cortes_rebatidos_dxf`),
e `DesenhoPlantaMixin.aplicar` mandava toda diferença para o redesenho inteiro na hora quando havia qualquer corte. A
mesma obra importada na nuvem deu os mesmos ~150–200 ms; a .estr da OBRA-7 do pacote da emissão, sem cortes, nunca passou por aqui.

**O que mudou:** o caminho das duas etapas (IU.F105) vale com cortes: a 2ª etapa é o redesenho de sempre e refaz os
cortes. Os caminhos curtos que deixam o resto da planta como está (só desenhos, figuras iguais) continuam sem cortes.
`_desenhar_cortes` só mede a caixa da planta (`caixa_do_desenho`, que percorre a cena inteira: ~60 ms por redesenho no
notebook) quando há corte completo, o único que a usa; e a caixa deixa de fora os desenhos e eixos que o redesenho por
partes (MS.2) ainda tem na cena nesse ponto. Isso corrige também um erro antigo: depois de um desfazer, o corte completo
descia na planta (a caixa contava os eixos do desenho anterior, que no desenho inteiro só entram depois dos cortes).

**Medido** (nuvem, OBRA-7 importada, A/B × main, n = 8, `medir_modelador.py` ESPERAR_PRE=1): 1º quadro LAZER mover pilar
123 → 9, mover viga 147 → 46, grip 159 → 45, apagar viga 186 → 43, apagar laje 203 → 22, lançar pilar 162 → 27 ms;
TÉRREO 115–131 → 9–29 ms. «Depois» (2ª etapa) 33–61 ms.

**Provas:** `tools/bench/igual_pintura.py` DUAS=1 main × ramo, LAZER/TÉRREO/GARAGEM, 30 imagens iguais;
`tests/test_duas_etapas_com_cortes_iu_f141.py` (cortes local e completo: apagar, desfazer, dois comandos no mesmo quadro,
planta igual à desenhada inteira; caixa só com corte completo); na obra importada, 11 apagar/desfazer iguais à inteira.

**Pendências:** «depois» do mover viga no LAZER ~60 ms; remedir no notebook com o PR na main.
