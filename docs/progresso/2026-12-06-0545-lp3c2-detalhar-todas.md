## 06/12/2026 — LP.3c2: Detalhar todas, catálogo de perfis, edição dos diagramas e altura da laje na RPU

- `lajes/detalhar_rpus.py` (novo, sem Qt): «Detalhar todas» com as 3 opções do TQS (estado `detalhe` na RPU:
  assinatura, critérios do projeto da RPU, número de cabos e perfil preservados), `elevacao_completa` (a elevação da
  RPU com critérios, edições e alturas; a janela passou a usá-la), `tensoes_excedidas` e o relatório geral (DETTOD).
- `lajes/diagramas_rpu.py` (novo, sem Qt): alterar ponto, escalar ponto e redução de momentos negativos (NBR 6118,
  14.6.3) sobre a envoltória extraída; altura da laje por faixa.
- `lajes/perfil_cabo.py`: catálogo (para_catalogo, do_catalogo com espelhar e transladar, alturas_do_catalogo).
- Modelo: RPU com `alturas`, `edicoes_diagrama` e `detalhe`; `PerfilCatalogado` no edifício (`perfis_cabos`, comandos
  criar/apagar com desfazer, fora da assinatura do processamento); arquivo lê e grava.
- Janela: Planta › Detalhar todas ligado (janela com as 3 opções e o texto de cada uma, «Gravar relatório geral»,
  relatório com «Salvar…»); Elevação › Altura da laje, Catálogo de perfil (Catalogar, Importar) e Diagramas (Alterar
  ponto, Escalar ponto, Reduzir negativos, Restaurar). Visualizar da Elevação em duas linhas para a faixa caber em 1700 px.
- Hipóteses em D-1158 (próxima D-1159). Testes: `test_lajes_protendidas_detalhar.py` (12) e 3 da tela.
- Capturas: lajes-protendidas/capturas-estructo/lp3c2-*.png. Aguarda ok visual.
- Pendências: conferir no TQS o DETTOD, Alterar ponto e Redução de momentos (D-1158); LP.4 (hiperestático) em seguida.
