## 07/12/2026 — EO.4: lajes treliçadas em folhas positiva e negativa, como a entrega real

Decisão do Eng. Rodrigo (cartão de 07/12/2026, depois da comparação da emissão da OBRA-3 com a entrega real: «Sim, como
a entrega real»). Referência: folhas 027 (positiva) e 028 (negativa) da entrega real, só no material privado.

- `aplicacoes/trelicada_desenho.py`: a planta positiva das maciças entra na planta de montagem (`juntar_positivas`;
  com a armação do TQS, só nomes e tarjas, os ferros já estão na montagem); a fabricação leva a tabela de vigotas
  embaixo e o aço das vigotas leva a relação/estimativa de blocos embaixo (`empilhar`), uma coluna cada, para caberem
  ao lado da planta; o detalhe típico «parede sobre laje» (LAJ-VIGOTA-JUSTAPOSTA da biblioteca do escritório) nas duas
  folhas; cada documento diz a folha e a ordem (`marcar_folha`).
- `desenho/gerar_folhas.py`: o pavimento com treliçadas ganha «Det. armadura das lajes - arm. positiva» e «… - arm.
  negativa»; os outros continuam numa folha. `arvore_detalhes.detalhes_para_puxar` respeita a ordem pedida.
- `desenho/carimbo.py`: no carimbo do escritório, o título com « - » vai em duas linhas (ARMADURA DAS LAJES / ARM.
  POSITIVA), a segunda na linha da escala, que a folha de armação não usa.
- Revisão (07/12): critérios por pavimento `lajes_trelicada_detalhe_tela_folha` (detalhe da tela fora da negativa
  por padrão, como a 028) e `lajes_trelicada_parede_sobre_laje` (padrão «Só na positiva»); fabricação por coluna, como
  a 027.
- Testes: `tests/test_lajes_trelicada_folhas_eo4.py`; `test_fatia_laje_trelicada` com a ordem nova (decisão do Rodrigo,
  não é oráculo de cálculo).
- Dúvida: D-1340 (disposição decidida; padrão do critério de parede sobre laje como hipótese até o ok visual).
- Pendências: ok visual do Rodrigo (capturas lado a lado da OBRA-3); tarja «IMPOSSÍVEL DIMENSIONAR» nas treliçadas
  importadas é da EO.2.
