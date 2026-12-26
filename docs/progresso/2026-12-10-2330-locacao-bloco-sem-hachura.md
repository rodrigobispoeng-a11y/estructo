## 10/12/2026 — D-1741: bloco tracejado e sem hachura na locação das estacas

- `estructo_ui/planta/desenho.py`: as faces cinza do bloco (D-1621) só entram quando o contorno do bloco não está
  tracejado no estilo; a folha da locação das estacas (estilo da D-1603) fica com o bloco tracejado, sem hachura.
- Teste novo em `tests/test_rotulos_plotagem_22_11.py`. OBRA-2: captura enviada ao Eng. Rodrigo.
