## 26/12/2026 — AUD: cordão de solda só com momento

Achado da leitura linha a linha de `estructo/aco/`. No cordão isolado, o momento em volta do próprio eixo é resistido pela garganta e era somado como um acréscimo da força do
cordão. Sem força nenhuma, o acréscimo se perdia e a solda saía com esforço zero, contra a segurança. Agora ele vale sozinho, na direção da normal.

O caso é raro: basta uma força qualquer no cordão para a conta antiga valer, e ela não muda.

Teste: `tests/test_cordao_so_com_momento.py`, com a conta à mão. Nada a reprocessar nos modelos com peso próprio.
