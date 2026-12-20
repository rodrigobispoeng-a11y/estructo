## 20/12/2026 — JA.25: Blocos de detalhes prepara a cópia seguinte só depois de fechar

Medida antes (nuvem, xvfb, main eccce37, biblioteca padrão do escritório de 24,6 MB, `tools/bench/medir_blocos_detalhes.py`
novo, com `coleta_lixo` instalado e projetos congelados como o `app.py`): da 2ª abertura em diante, construtor
271–353 ms e, em 2 a cada 6 aberturas, a coleta de lixo (~180 ms) caía entre o `show` e a 1ª pintura (total
300–520 ms). No notebook (JA 4) o construtor era 0,39–0,45 s, com 79 ms de `gc.collect` dentro da abertura.

Causa: o `dt.abrir` do construtor entregava a cópia pronta e já começava a desfazer a seguinte (JA.23) numa linha de
fundo; ela disputava a vez do Python com a montagem da janela (o `ceder` dá a vez entre detalhes, mas cada
`pickle.loads` de um detalhe segura a linha) e deixava ~1 milhão de objetos novos para o temporizador da coleta. Com a
cópia seguinte começada só depois de fechar, o construtor cai a um terço.

- `estructo/desenho/detalhes_tipicos.py`: `abrir(caminho, preparar_seguinte=True)` e `preparar_seguinte()`.
- `estructo_ui/janelas/detalhes_tipicos.py`: abre com `preparar_seguinte=False`; `done` chama `dt.preparar_seguinte()`.

Depois (mesmo container, 2 rodadas de 7 aberturas): construtor 94–140 ms, até a 1ª pintura 15–20 ms, total 110–159 ms.
Sem mudança de tela. Teste novo `tests/test_blocos_detalhes_copia_ao_fechar_ja25.py` (oráculo: leitura estrita
`_de_texto`; nenhuma linha nasce com a janela aberta; ao fechar, a cópia seguinte começa e sai igual).

Pendência: remedir no notebook (OBRA-7) pelo atalho.
