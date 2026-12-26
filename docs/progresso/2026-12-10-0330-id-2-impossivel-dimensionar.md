## 10/12/2026 — ID.2: tarja «IMPOSSÍVEL DIMENSIONAR» em alavancas, escadas, piscinas e cortinas

O que mudou:
- `aplicacoes/impossivel_dimensionar.py`: `de_alavanca`, `de_escada`, `de_piscina`, `de_cortina` e o crivo
  `recusa_alavanca`, `recusa_escada`, `recusa_piscina`, `recusa_cortina` (D-1291); `Vista.linhas` (degraus, divisa);
  vistas empilhadas (escada e piscina, como no detalhe armado).
- Alavanca: `AlavancaProcessada.recusa` e `avisos` (ELS não recusa mais; vai à Central como aviso).
- Escada: `escada_lisa_calculo.NaoCabe`; `Dimensionamento.recusa`; `escada_lisa.recusa_da_escada`.
- `detalhar`: alavanca, piscina e cortina recusadas; as plantas do fundo da piscina e os típicos/longarinas da
  cortina antigos saem quando o elemento fica impossível.
- `laje_desenho._tarjar_recusadas`: o nome e a espessura da laje recusada na planta.
- `arvore_detalhes.e_contencao`: muro e cortina impossíveis na pasta Contenções.

Testes: `tests/test_impossivel_dimensionar_id2.py` (14) e os das aplicações tocadas.
Capturas: `docs/capturas/id-2-*.png` (armado × impossível lado a lado). Aguarda o ok visual do Eng. Rodrigo.
