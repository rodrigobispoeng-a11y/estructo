## 24/12/2026 — SE.4b: radier na tela e na prancha

- **O que mudou:** o radier entra no processamento global, no grupo das fundações, e sai com janela de resultados, avisos na Central, relatório, memória e
  pranchas.
- **Janela:** mapas em cores da tensão no solo, do recalque e dos momentos nas duas faces, com o valor sob o cursor, ao lado da tabela de todas as
  verificações. Abre em Dimensionamento › Fundações › Resultados.
- **Pranchas:** armadura inferior e superior em folhas separadas, malha e reforços; corte da borda com as camadas, as dobras e as emendas; detalhe da
  punção de cada pilar que pede armadura. A planta das lajes não traz mais o radier.
- **Cálculo novo:** abertura de fissuras, emendas alternadas das barras de 12 m e dobras da borda (D-2818).
- **Correção:** o shaft hospedado no radier passou a contar como furo. Antes a armadura passava por dentro dele e o volume não o descontava.
- **Correção na grelha:** a ponta de um radier de borda muito inclinada ficava com uma barra solta sobre as molas e a análise parava. Ela agora se liga ao
  resto pelas barras da borda (T.10).
- **Revisão independente:** a primeira rodada reprovou as emendas (reforço acima de 12 m fora da prancha, ponta curta em radier alto, borda inclinada com
  barra acima de 12 m). Corrigido, com um teste para cada caso.
- **Conferência:** contas à mão da fissuração, do traspasse e das barras; peso das plantas igual ao do cálculo a 0,5 %; contorno em L, furo e borda
  inclinada. Capturas com `tools/bench/capturar_radier.py`.
- **Pendências:** reforço em volta de furos e nos cantos reentrantes (D-2818); SE.5, radier estaqueado.
