## 15/12/2026 — RR.10: janelas de consulta reaproveitam o resultado do global

Pedido do Eng. Rodrigo (15/12, 04h02 UTC): com o global feito e o modelo sem mudança, nada deve pedir de novo a
grelha, os esforços ou o pórtico.

Varredura das chamadas da interface que resolviam de novo (`resolver_grelha`, `processar_pavimento`,
`portico_resolvido`):

| Onde | Antes | Agora |
|---|---|---|
| Visualizador de grelha (abrir/trocar pavimento) | resolvia a grelha | a do global |
| Visualizador de esforços, modelo «Grelha • pavimento» | resolvia a grelha | a do global |
| Faixas de esforços das lajes | resolvia a grelha | a do global |
| Diagrama do detalhamento de lajes | já usava (RR.1) | mesma busca, módulo comum |
| Ações do editor de cabos da viga protendida | `processar_pavimento` (grelha + todas as vigas da planta) | cópia rasa da grelha do global |
| «Refazer pelo cálculo» de um detalhe | resolvia a grelha da planta | grelhas do global (`grelhas=`) |
| Planta de cargas | `portico_resolvido` (pórtico inteiro) | `portico_completo`: o guardado pelo global |

- `estructo_ui/resultado_do_global.py`: `grelha_do_global` acha a janela principal (pais ou janelas de topo) e usa
  `_grelhas_do_global`, que confere as assinaturas do modelo (D-16) e lê o global da sessão ou o guardado em disco
  (GD.9). Modelo mudado: None, e cada janela resolve como antes.
- `PorticoResolvido.com_extras`: o pórtico guardado sem o enrijecido e o VTN (o do visualizador) não serve à planta
  de cargas; `execucao_global.portico_completo` resolve e guarda nesse caso.
- Fica de propósito: o editor de lajes protendidas resolve a grelha sem o hiperestático automático (outra grelha,
  LP.4); os comandos «Processar» do menu continuam refazendo (pedido explícito).
- Teste: `tests/test_rr10_reaproveitar_global.py` (oráculo: a conta de antes no próprio teste; com o global, a de
  antes trocada por uma que falha; sem ele, resolve como antes).

Pendência: o pórtico só fica guardado na memória da sessão; reaberta a obra, o visualizador de esforços e a planta
de cargas resolvem o pórtico uma vez (as grelhas já vêm do disco, GD.9).
