## 28/12/2026 — TK.7b: template de desenho conferido no Tekla

- Com o ok do Eng. Rodrigo, uma rodada no Tekla 2025, no modelo de teste: pórtico provisório (`tools/bench/tekla_pecas_de_aco.cs`), desenhos de conjunto, chapa e montagem
  impressos em PDF e medidos. O modelo foi fechado sem salvar, e os desenhos do teste, apagados.
- Corrigido: lugar dos textos das listas, escala vazia, quantidade e peso das chapas iguais (`SUM`), parafusos que não apareciam, espessuras (0,2 e 0,6 mm), títulos
  sublinhados, furos com moldura, solda nas chapas, marcas que faltavam na montagem, impressão em A4.
- Corrigido depois da última impressão, pela medida do PDF: cantos da moldura da marca, acento do «DIÂMETRO» e centro dos valores nas colunas.
- Revisão independente: reprovada na primeira rodada por duas afirmações (largura da letra do campo, que era 0,848 e não 0,8167, e o símbolo dos furos, visto só em 21 mm); corrigidas.
- O teste da soma mudou de `CLOSESUM` para `SUM`: o oráculo da conta (2 vigas x 2 chapas = 4) é o mesmo; o que mudou foi a palavra que faz o Tekla somar.
- Testes: `tests/test_tekla_template_tk7.py`. Resultado ponto a ponto: `docs/duvidas/D-3659.md`; o que o Tekla faz: `docs/inventario/TEKLA-TEMPLATE.md`.
- Pendência: TK.7c, o template do concreto.
