## 11/12/2026 — EM.7: emissão com a tabela separada uma vez e a folha montada uma vez

- `refazer_plantas_das_folhas` separava a tabela de consumo da planta refeita duas vezes (em `mesmo_desenho` e em
  `trocar_dxf`; cada `separar_tabela` grava o DXF em texto e o lê duas vezes) e relia o desenho guardado. Agora separa
  uma vez e passa o resultado (`separada=`); o guardado é conferido pelo texto (`_assinatura_do_texto` e
  `_sem_regiao_da_tabela`, com `lru_cache` pequeno pelo texto).
- `emitir`: a folha montada uma vez por `dxf_da_folha` e passada ao DXF e ao PDF (`montada=`); o DXF volta com as
  imagens apontando para os PNGs de origem, para o PDF.
- Medida (OBRA-7, sem perfil, sobre o EM.5): perspectivas 33,3 → 25,7 s; locação 23,5 → 20,4 s; fôrmas 33,2 → 30,7 s;
  vigas 1,49 → 1,14 s. Os 6 DXF iguais; os PDF iguais, menos os dois de planta, que mudam de uma emissão para outra já
  na main (uma imagem dentro do PDF; conferido com duas emissões da main).
- Teste: `tests/test_planta_separada_uma_vez_em7.py` (oráculo: as chamadas sem `separada`).
