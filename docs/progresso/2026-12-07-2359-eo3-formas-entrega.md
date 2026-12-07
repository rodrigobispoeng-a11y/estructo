## 07/12/2026 — EO.3 planta de fôrmas no nível da entrega real

- Título de três linhas («PLANTA DE FÔRMAS DO PAVIMENTO …», «NÍVEL», «ESCALA»), 5 / 3,75 / 2,5 mm, no canto superior
  esquerdo; na locação, embaixo (`desenho/formas_entrega.py`).
- Detalhes típicos sugeridos por pavimento e lembrados (D-1320), em coluna junto das notas.
- Cotas internas automáticas também no projeto importado, sem repetir as existentes (D-1321).
- Arquitetura ao fundo em cinza, recortada, com nome e área dos ambientes (D-1322).
- Cortes automáticos do edifício criados antes das plantas: as marcas saem nas plantas geradas na mesma vez.
- Critérios de pranchas, grupo «Planta de fôrmas». Testes: `tests/test_eo3_formas_entrega.py`.
- Comparado lado a lado com a entrega real de uma obra (capturas fora do repositório). Pendências: locação em 1:50
  (bolhas dos eixos de um lado só), pavimento pequeno na folha do vizinho (Cob. Hall), cor das cotas.

## Rodada 3 (07/12/2026, revisão do coordenador)
- Notas da entrega R01 (template particular, fora do repositório): valores do projeto nos rótulos novos (D-1324).
- Locação geral dos eixos 1:200 na folha de locação: lote lido da arquitetura (trapézio), arquitetura e pilares ao
  fundo, eixos das pontas longe da divisa, cotas nos quatro lados (D-1325).
- Folha com pavimento encartado: assunto com os dois pavimentos e tabela de consumo somada.
- Detalhe típico da sapata na folha de locação entre a locação geral e o corte (sobra da reserva do corte).
