## 28/11/2026 — L.6k: curva carga × flecha

`analitico.curva_carga_flecha.curva_carga_flecha(proc, projeto, edificio, no_id=None, ocorrencia=1, etapas=None)`: roda a
grelha incremental (no mínimo 10 etapas) com o aço real das vigas e das lajes e devolve `CurvaCargaFlecha(combinacao,
no, pontos)`, com `PontoCurva(fracao, flecha, flecha_linear)` por etapa e `fracao_fissuracao` (primeira etapa mais de 1 %
acima da linear). `els_grelha.EtapaCarga` guarda os deslocamentos de todos os nós de cada etapa (`w`, fora da
comparação). Pedido da frente TQS × Estructo para o painel «linear × não linear» do botão Flechas.

Teste: `test_curva_carga_flecha_do_pavimento` (laje 4×16, 11 pontos, fissuração em 0,6 da carga, curva crescente e
igual à linear antes da fissuração).

Pendências: fluência por elemento (φ por barra); CT-D4f contra o TQS.
