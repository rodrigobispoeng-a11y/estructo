## 24/12/2026 — MF.9: arrancamento, água, P-Δ, modos de vibração e sólidos na calculadora de elementos finitos

- MF.9a, carga última: modelo de arrancamento (eq. 3.6 do livro do CSFM) nas barras abaixo da taxa crítica, opção em Armaduras. Vigas de
  Huber (6 casos) a cerca de 2 % do livro; TA12, 480 kN contra 487. O exemplo do dente Gerber vem com a opção desligada. D-2654.
- MF.9b, pressão hidrostática e empuxo (γ·K) em linha, área e face de sólido, com o nível na malha. Oráculos: resultantes de estática e placa quadrada com
  carga triangular (Timoshenko e Woinowsky-Krieger).
- MF.9c, P-Δ e P-δ por combinação. Oráculos: viga-coluna, balanço, coluna que se apoia na vizinha, Euler e flambagem de placa (Timoshenko e
  Gere). D-2656.
- MF.9d, aba Vibração: frequências, participação das massas, forma do modo em cores e em movimento, massa por caso. Oráculos: viga (Clough e
  Penzien), dois graus de liberdade (Chopra), placa (Timoshenko). D-2657.
- MF.9e, sólidos prismáticos em hexaedros: botão «Extrudar», apoio, mola, carga e água por face, tensões nos eixos globais, corte por plano. Oráculos:
  teste do remendo e balanço de MacNeal e Harder, prisma, muro com água, Euler e vibração. Limite de 15 mil elementos (20 s). D-2655.
- Modelos prontos novos: pórtico esbelto com P-Δ, reservatório com água e bloco sobre quatro estacas em sólidos.
- Capturas: `docs/capturas/MF.9-*.png`.
- Pendências: ok visual do Eng. Rodrigo; MF.10, a comparação com o SAP2000, que não foi feita para estes cinco itens.
- Revisão independente: reprovada na 1ª rodada; os seis erros foram corrigidos com teste: leitura do nó com dois materiais, mínimo de 8 trechos por barra no
  P-Δ, momento em ponto só de sólido (agora recusado), ampliação por direção, sólido em análise 2D e ponto da base que leva o topo junto. Também: nível da
  água como linha da malha na extrusão horizontal, aviso das barras pelo arrancamento e arquivo antigo sem essa opção.
- 2ª rodada: restou um ponto, o indicador da ampliação do P-Δ com vento fraco ou perto da carga crítica; corrigido com teste (2 kN de vento sob viga
  flexível e balanço a 0,99 da carga crítica), junto com três ressalvas menores. Não houve 3ª rodada.
