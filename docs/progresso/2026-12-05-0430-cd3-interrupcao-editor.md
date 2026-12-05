## 05/12/2026 — CD.3 Linha de interrupção no editor do ampliado

- Fila do HANDOFF (seção «Chamada de detalhe ampliado»): o editor do detalhe ampliado mostrava o limite como retângulo
  reto, enquanto a folha (CD.1, pedido de 04/12/2026 19h37/20h10) já desenhava a linha de interrupção cinza médio com
  zigue-zague onde o desenho cruza o limite, e o recorte do original seguia essa linha: no editor sobravam pontas do
  traçado para fora do retângulo.
- `chamada_detalhe.id_do_limite` e `contorno_de_interrupcao` (m do documento): o mesmo contorno da folha, agora usado
  por `ruptura_no_dxf` e pelo editor.
- `VistaDocumento`: com o original no projeto, o retângulo gerado do limite fica oculto (`_limite_trocado`, também nas
  edições parciais) e a linha de interrupção entra como item cinza médio (ACI 8), opaco, acima do fundo esmaecido e
  abaixo das anotações, sem seleção nem snap. Some com o nível «Limite do detalhe» desligado. Sem o original no
  projeto, volta o retângulo (como na folha).
- Teste: `test_editor_do_ampliado_mostra_a_linha_de_interrupcao` (pontos à mão do caso da folha, igualdade com o
  contorno do DXF da folha, nível desligado, original ausente).
- Captura: editor antes × depois no Det. A (P6 da planta de fôrmas do Tipo do edifício-modelo).
- Pendências: CD.4 (tag viva).
