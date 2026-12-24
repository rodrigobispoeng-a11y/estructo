## 23/12/2026 — N.8: treliças de perfis reais e catálogos de perfis de aço

- Catálogo com 351 perfis: U laminado, W, HP e cantoneira de abas iguais da Gerdau; U simples e U enrijecido (Ue) dobrados.
  As medidas foram conferidas uma a uma contra a área e a massa publicadas (`tests/test_perfis_metalicos_n8.py`).
- Parâmetro de lista nos objetos paramétricos: o valor se escolhe pelo nome do perfil, e digitar um pedaço do nome procura.
- Treliças: a opção «Perfis reais» troca o perfil quadrado por banzos em U abertos para dentro, dupla cantoneira dentro do U
  nas diagonais e nos montantes, e duplo U nos montantes dos apoios. Cada posição aceita outro perfil do catálogo; o banzo
  aceita também Ue, W e HP. O par que não cabe dentro do banzo é recusado, com as medidas.
- A janela mostra os cortes do banzo com o que entra nele e a massa de aço. No IFC cada peça leva o perfil e a massa.
- Dois objetos novos em «Perfis metálicos»: viga e pilar de qualquer perfil do catálogo.
- Conferência das peças: nenhuma atravessa outra, nas 21 treliças e em quatro tipos de banzo, salvo os casos da D-2711.
- Revisor independente: reprovado na primeira rodada (desenho da janela fora da horizontal, ponta do banzo em uma água, massa
  depois de escalar); corrigido com testes, junto com os achados leves.
- Capturas: `docs/capturas/N8-trelica-perfis-reais-{janela,3d}.png`. Hipóteses na D-2711.
