## 20/12/2026 — JA.21: gráficos (pyqtgraph) na pré-carga

Perfil da 1ª abertura da Seção oblíqua na OBRA-7 (nuvem, `PERFIL=1a`): ~0,19 s no import do `pyqtgraph` (também
usado pela calculadora de estaca e pela análise dos pilares). No notebook a 1ª abertura da Seção oblíqua era 1,03 s.

- `estructo_ui/pre_carga.py`: `pyqtgraph` no fim de `MODULOS`. O import não cria objeto do Qt (a limpeza dele se liga
  no 1º `GraphicsView`, na linha da tela); teste novo importa na linha de fundo e desenha um gráfico depois, sem aviso
  do Qt.

1ª abertura da Seção oblíqua (3 processos novos cada, alternados): 481–777 (mediana 515) → 361–568 (444) ms. Sem
mudança de tela. Remedir no notebook.
