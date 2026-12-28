## 26/12/2026 — AUD: aviso da torção que a verificação das barras não conta (D-4140)

**O que mudou:** a verificação dos perfis de aço deixava de fora a torção do pórtico sem dizer nada. Agora a peça em que ela pesa ganha um aviso com o valor, a combinação e até onde o
aproveitamento pode chegar, e a Central lista essas peças. O aproveitamento e o «atende» não mudam.

**Testes:** `tests/test_torcao_ignorada.py`, com o equilíbrio da viga com balanço de lado e as tensões do perfil I à mão. No galpão de exemplo (279 peças), nenhum aviso.

**O que reprocessar:** os edifícios com barra metálica presa de lado noutra (marquise, balanço, carga fora do eixo), para ver se há aviso.
