## 27/11/2026 — S.11a: forças de vento da NBR 6123:2023 e vento e desaprumo no pórtico

Pedido do Eng. Rodrigo (27/11/2026, 20h09 Cuiabá, thread «Verificar estabilidade global e vento»). Decisões dele por
cartão: D-366 (S2 no meio da faixa, como o TQS), D-367 (8 casos ±e), D-368 (critério desligado até comparar).

O que mudou:
- `estructo/cargas/forcas_vento.py` (novo): S2 (5.3.3, Tabelas 1 a 3, linha «< 5» e categoria V até 10 m), Vk, q,
  forças por piso nos modos «meio da faixa (TQS)» e «cota do piso (IBRACON)», cota inicial, torção pela excentricidade.
- `estructo/analitico/vento.py` (novo): casos de vento do edifício (Ca digitado ou o automático da D-472), cargas
  nodais nos topos dos lances de pilar de cada piso com a resultante no centro da fachada ± e, tipo «vento» nas
  combinações; `acoes_horizontais` junta o desaprumo (S.6) e o vento quando o critério está ligado.
- `aplicacoes/pilares_do_modelo.portico_resolvido`: chama `vento.acoes_horizontais` (sem efeito com o critério
  desligado, o padrão).
- Critérios novos (Análise global): `analise_acoes_horizontais` (0) e `vento_cota_s2` («meio da faixa (TQS)»).
- ROADMAP: S.11 com as fatias seguintes (S.11b comparação com o TQS, S.11c α e relatório, S.11d ELS, S.11e P-Δ).

Testes: `tests/test_vento_forcas.py` (Tabela 3 da norma; IBRACON vol. 2, 12.7.3, direções x e y, com a diferença do
1º piso provada à mão; meio da faixa à mão), `tests/test_vento_portico.py` (forças por piso à mão, ΣF e resultante
em y = 1,25 ± e, combinações com ψ0 = 0,6 do vento, γz das combinações com vento); contagens de critérios em
`test_janela_criterios.py` e `test_criterios_por_elemento.py`. Todos passam.

Pendências: S.11b (comparação com o PORALF/FOR0001.POR do Mod-Padrão e ligar o critério); material do Kimura sobre
pilares pedido ao Eng. Rodrigo (não estava nas pastas liberadas).
