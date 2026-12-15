## 15/12/2026 — GR.3 Desenho da grelha: cargas de trecho e concentradas como o TQS

- Medido no GRE0003.DWG e no FOR0003M.GRE do modelo-padrão (Tipo, TQS V26; notebook, só leitura): D-2341.
- `estructo/analitico/desenho_grelha.py`: o «Cd» do GR.2 (hipótese) sai; a carga de trecho da viga tem o rótulo só com o
  valor, na pilha das cargas da viga (caso a caso, trechos antes da barra inteira), e as linhas de chamada com setas no
  nível 12; trechos só se juntam da mesma fonte. Cargas concentradas: $CE (elipses) e «CE…»/«a<caso>CE…» no nível 234,
  no ponto da carga (posição na barra + braço do momento de transporte).
- Níveis da grelha pelo nome na tabela do DWG: pilares 207, lajes 233, ELA 236, rígidas da laje 237, I40 238 (o GR.1
  lia o índice 74/81/84/85/86); cores do DXF pela tabela. Oráculo do GR.1 corrigido: aguarda o aceite do Eng. Rodrigo.
- `estructo/tqs/dwg_r10.tabela_niveis` e `dwg_para_dxf`: a camada do DXF convertido é o nível do TQS (antes o índice).
- Testes: `tests/test_desenho_grelha_gr3.py`, `tests/test_tqs_dwg_niveis_gr3.py`; GR.1/GR.2 ajustados.
- Capturas: `tools/bench/capturar_gr3.py` (janela real com as cargas do FOR0003M.GRE) e `tools/bench/gre_json_png.py`
  (recorte do DWG do TQS lido no notebook, fora do repositório); lado a lado com `lado_a_lado_gr.py`.
- Pendências: GR.4 (cores na tela dos níveis 12 e 234; outros leitores do DWG com a tabela de níveis).

Aprovado pelo Eng. Rodrigo em 15/12/2026 18h07 (Cuiabá), inclusive a troca dos níveis do oráculo do GR.1.
