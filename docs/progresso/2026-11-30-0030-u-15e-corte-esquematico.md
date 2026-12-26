## 30/11/2026 — U.15e corte esquemático no memorial

- O que mudou:
  - `aplicacoes/memorial_descritivo.corte_esquematico` desenha o corte como `Figura` na seção «Descrição do edifício», logo depois da tabela dos pavimentos. O traçado segue o corte dos Dados do edifício (`estructo_ui/corte_esquematico.py`), sem Qt:
    - três vãos, com pilares de 0,50 m e laje de 0,40 m na cota de cada ocorrência;
    - ático, barrilete, casa de máquinas e reservatório reduzidos ao vão central;
    - a fundação sob a base pelo tipo do edifício: sapatas, blocos com duas estacas ou radier;
    - à esquerda o nome, à direita o nível e no vão central o pé-direito.
  - Edifício alto (faixa < 4,5 mm no papel): só a 1ª e a última repetição de cada pavimento levam texto, sem o pé-direito no vão central. Dois textos nunca ficam a menos de 3 mm.
  - `memoria.Figura.extensao`: pontos que entram na caixa da figura sem ser desenhados (o espaço dos nomes e das cotas).
  - `memorial_pdf._figura`: nova âncora «esquerda».
- Testes: `tests/test_memorial_u15e_corte.py` (4, oráculos à mão).
- Capturas: `/mnt/project-files/estructo/memorial/u15e/` (edifício-modelo, sapatas com barrilete, 60 pavimentos).
- Pendência: ok visual do Eng. Rodrigo.
