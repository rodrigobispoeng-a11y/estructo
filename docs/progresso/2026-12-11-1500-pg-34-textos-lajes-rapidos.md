## 11/12/2026 — PG.34: plantas de lajes do processamento global com o arranjo rápido dos textos

Pedido do Eng. Rodrigo (11/12/2026 08h00 Cuiabá): «podemos admitir uma certa sobreposição de textos no processamento
global e adicionar um segundo processamento na fase de detalhamento e emissão, aonde o usuário indica a otimização do
detalhamento de armaduras», só nas lajes, se o ganho valer a pena.

Medida (OBRA-3, desenho das plantas sobre o mesmo cálculo, com o PG.33): 26,6 → 2,2 s; passo de detalhamento do
global com 3 processos 26,0 → 18,0 s sem os dois arranjos finos
(`_resolver_choques_finais` e `_afastar_textos_das_linhas`); encostos de texto (teste `colisao_textos`, Romans) 306 →
425 nas plantas todas (Superior negativa 3 → 46, Hall 10 → 32).

O que mudou:
- `laje_desenho.textos_rapidos()`: sem os dois arranjos; a planta leva `aplicacao["textos_rapidos"] = True`. Os
  processos de trabalho (PG.27) recebem o modo de quem encomendou.
- Processamento global: plantas de lajes no arranjo rápido, salvo o critério `lajes_textos_otimizados_no_global`
  (Lajes: detalhamento, padrão não).
- `detalhar.otimizar_textos_lajes` (comando `otimizar_textos_lajes`): refaz as plantas pelo cálculo com o arranjo
  completo (o desenho de sempre), um pavimento por vez; planta editada à mão não é refeita. Decisão do Eng. Rodrigo
  (11/12/2026 08h42 Cuiabá): roda sozinha no «Gerar detalhamento» (pavimentos escolhidos, categoria lajes) e no
  «Emitir» (plantas das folhas escolhidas), sem botão próprio; ou o usuário ajusta à mão no editor.
- `detalhar.detalhar`: a planta já otimizada, diante da rápida do mesmo cálculo, fica como está.
- Emissão pelo domínio (IA): aviso por folha com planta rápida.

Testes: `tests/test_lajes_textos_rapidos_pg34.py`. Capturas lado a lado em capturas/pg34 (fora do repositório).
