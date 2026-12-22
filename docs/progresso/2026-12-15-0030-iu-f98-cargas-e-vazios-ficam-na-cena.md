## 15/12/2026 — IU.F98: cargas e X dos vazios iguais ficam na cena

Continuação dos cortes do modelador (Eng. Rodrigo, 14/12/2026: metas de desempenho avançadas).

Achado (região repintada depois do comando, OBRA-7 TÉRREO): a cada comando os ~160 grupos de carga saíam da cena com o
resto do redesenho e voltavam (os mesmos itens, M3): a região suja cobria a planta inteira em ~600 retângulos e a
pintura levava ~50 ms em todo comando. No mover e no apagar viga, os 28 X dos vazios também eram refeitos todos
(todos ou nenhum), sujando metade da planta.

O que mudou:
- `CargasPlantaMixin._desenhar_cargas`: os itens das cargas ficam fora do `resto` (gravados à parte); o grupo igual nem
  sai da cena, o que mudou ou sumiu sai ali. A ordem de empilhamento é a da planta desenhada inteira: cada item refeito
  vai antes do próximo item mantido de mesmo Z (os refeitos encadeados), o grupo mantido fora da ordem de antes é
  refeito, e o que entrou antes das cargas no redesenho vai antes do primeiro de mesmo Z. `_cargas_guardadas` passou a
  ser estado da cena de cada pavimento (`ESTADO_DA_CENA`). Os grupos mantidos ficam fora do estilo por partes (como as
  cotas mantidas).
- `_desenhar_vazios`: X por X (fica cada X igual a um do redesenho anterior, na ordem; o novo entra antes do próximo
  que ficou).

Medida (OBRA-7, nuvem, P50 do total comando + pintura, com a coleta de lixo como no programa): ver o PR.
Igualdade: 124 comandos (valida_f91) + 119 (apagar viga, desfazer, mover viga) em 3 obras com
`ESTRUCTO_CONFERIR_PLANTA=1` e o retrato do MS.2: 0 diferenças. Teste novo `tests/test_cargas_ficam_na_cena_iu_f98.py`.

Lição para quem mede: os roteiros de medida precisam chamar `coleta_lixo.instalar(app)` e `congelar_projetos()` como o
`app.py`; sem isso a coleta automática do Python (~65 ms na OBRA-7) cai no meio das medidas.
