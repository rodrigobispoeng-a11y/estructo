## 27/12/2026 — AS.7e: mudar a distribuição de um grupo de furos já lançado, e a ferramenta no 3D

- O grupo de furos, parafusos ou chumbadores guarda de onde veio: ponto no centro, ponto no canto, retângulo ou polar (D-3537).
- As propriedades ganham o grupo «Distribuição», com as medidas do arranjo em uso e a troca de um arranjo por outro. Vale para vários grupos de uma vez.
- Grupos antigos ou lidos de outro programa são reconhecidos quando os lugares fazem uma grade ou um círculo.
- A distribuição acompanha o grupo que se move, gira, espelha ou copia, e a boca escareada da chapa acompanha os furos.
- «Furos e parafusos» funciona no 3D: a face sob o cursor acende, com a prévia dos furos, captura de canto, meio, centro, furo e eixo, e coordenada a partir do canto.
- A recusa de uma propriedade aparece também na vista de trabalho.
- Vale para a IA, em `mudar_distribuicao_dos_furos`.

Testes: `tests/test_mudar_distribuicao_as7e.py`, `tests/test_face_no_3d_as7e.py` e `tests/test_mudar_distribuicao_na_tela_as7e.py`, com contas à mão.
Capturas: `tools/bench/capturar_as7e.py`.

Telas aprovadas pelo Eng. Rodrigo em 27/12/2026.
