## 20/12/2026 — JA.26: Central de critérios monta só a 1ª tela na abertura

Medida antes (nuvem, xvfb, main eccce37, Mod-Padrao, `tools/bench/perfil_comando_janela.py` com
`CLASSE=estructo_ui.janelas.criterios:JanelaCriterios`, 7 aberturas): comando P50 278 ms, construtor 217 ms; perfil:
48 `LinhaCriterio` montadas no construtor (0,10 s, mais 47 ms nos controles) e o `setWidget` da área de rolagem 66 ms.
A área de cartões mostra ~12 linhas numa janela de 760 px e ~20 numa tela de 1080 px.

- `estructo_ui/janelas/criterios_cartoes.py`: `LINHAS_IMEDIATAS` 40 → 20 e a montagem da abertura para no meio de um
  cartão (o resto dele fica à frente na fila, como as voltas do JA.13).
- `tests/test_criterios_cartoes_ja11.py`: o teste de editar no cartão rola até montar uma linha com chave (com 20
  linhas, nenhuma das primeiras é chave); o oráculo não muda.

Depois (mesmo container, 9 aberturas): comando P50 176 ms, construtor 131 ms. `telas_iguais_janela.py` (ROLAR=3):
conteúdo igual pixel a pixel; muda só o cursor da barra de rolagem (x 1259–1268), por haver menos linhas montadas.
Teste novo `tests/test_criterios_abertura_ja26.py`.

Pendência: ok visual do Rodrigo (cursor da barra); remedir no notebook (~0,5 s antes).
