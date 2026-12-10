## 10/12/2026 — Emissão da OBRA-7: duas plantas de locação na obra em blocos sobre estacas

Item: regra geral do Eng. Rodrigo (10/12/2026): obra em blocos sobre estacas sai com duas plantas de locação, a das
estacas e a dos blocos e pilares, como a entrega do escritório (OBRA-7, folhas 002 e 003).

O que mudou:
- `desenho/locacao_estacas.py`: estacas numeradas (pavimento de baixo primeiro, ordem natural dos blocos), número e
  cotas de cada estaca; blocos dos outros níveis de fundação na mesma planta (D-1494); a planta das estacas sem vigas,
  lajes e cotas internas (D-1495).
- `gerar_folhas`: folha «Planta de locação das estacas» (códigos LOC-EST e LOC-PIL), antes da dos blocos; formato da
  planta cresce até o A0 estendido antes de reduzir a escala (D-1493, critério `formato_cresce_planta`); detalhe das
  estacas em 1:25 na folha das estacas; pavimento só de fundações sem folha de fôrmas própria.
- Estilo de plotagem «Locação das estacas na folha» (D-1491).
- Relação do aço desce abaixo do detalhe que ocupa o alto da coluna dela também sem a coluna de notas.

Comparação lado a lado com a entrega em privado/ (pasta da emissão da OBRA-7) (fora do repositório).

Pendências: cotas das estacas a partir dos eixos; detalhe das estacas agrupado como a entrega (3 tipos); tabelas
«Fundação» e «Cargas de projeto», croqui de locação, detalhes típicos da locação, hachura dos setores e limite do terreno.
