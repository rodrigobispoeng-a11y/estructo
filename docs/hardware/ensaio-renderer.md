# Ensaio do renderer 3D: VTK × three.js (I.2, ADR-0005)

Gerado por `tools/ensaio_renderer/rodar.py` em 08/11/2026 23:20 (hora do notebook), no commit 6333cc9, no Predator
Helios 300. Sistema: Windows 11, Python 3.13.2, processador Intel64 Family 6 Model 141 Stepping 1, GenuineIntel.
Janela de 1600 × 900 px sem escala de tela (o tamanho real desenhado está na linha "Framebuffer"). Os dados brutos
(`ensaio-renderer.json` e `ensaio-renderer-brutos/`) ficaram no notebook, na pasta `docs\hardware`.

Placa usada por candidato (texto do OpenGL/WebGL), com `--preferir-gpu-dedicada` (preferência do Windows
devolvida no fim):

- VTK: NVIDIA GeForce RTX 3070 Laptop GPU/PCIe/SSE2
- three.js: ANGLE (NVIDIA, NVIDIA GeForce RTX 3070 Laptop GPU (0x0000249D) Direct3D11 vs_5_0 ps_5_0, D3D11)

Como ler: a primeira imagem conta da criação da janela (no three.js, com o Chromium, a página e a ponte) até a
malha desenhada; a carga da malha é só a parte da malha. O quadro é o custo de desenhar e terminar na GPU, sem
esperar a sincronia vertical. Edição, seleção e corte são medidos no Python, onde o modelador está (no three.js
incluem a ida e a volta pela ponte; o tempo só do desenho fica no JSON). O VTK seleciona pelo
`vtkHardwareSelector`, que redesenha a janela inteira em passes de ID; o three.js desenha só o pixel pedido (visão
de 1 × 1) com a cor = elemento; as duas são a prática recomendada de cada um. A seleção é a da barra fina alvo
(12,5 mm, a 8 m da câmera, com o conjunto atrás), com o número de acertos em 10 (no edifício, um lance de pilar da
fachada); as quatro vizinhas finas ficam a ≈ 1 px de folga. Os dois framebuffers têm 1600 × 900 em todos os
conjuntos, então os quadros se comparam. O corte é o primeiro quadro depois de ligar o plano.

| Medida | VTK 1k | three.js 1k | VTK 10k | three.js 10k | VTK 100k | three.js 100k | VTK edificio | three.js edificio |
|---|---|---|---|---|---|---|---|---|
| Elementos | 1000 | 1000 | 10000 | 10000 | 100000 | 100000 | 579 | 579 |
| Triângulos | 12000 | 12000 | 120000 | 120000 | 1200000 | 1200000 | 6948 | 6948 |
| Framebuffer (px) | 1600 × 900 | 1600 × 900 | 1600 × 900 | 1600 × 900 | 1600 × 900 | 1600 × 900 | 1600 × 900 | 1600 × 900 |
| Primeira imagem (ms) | 1038 | 2075 | 975 | 1731 | 4287 | 6464 | 705 | 1807 |
| Carga da malha (ms) | 18 | 155 | 19 | 99 | 179 | 270 | 5 | 58 |
| Quadro mediano (ms) | 0.2 | 0.6 | 0.5 | 0.8 | 2.5 | 1.1 | 0.4 | 0.5 |
| Quadro p95 (ms) | 0.6 | 1.1 | 1.2 | 1.6 | 3.7 | 1.5 | 0.7 | 0.8 |
| Quadro p99 (ms) | 1.2 | 1.5 | 1.4 | 2.4 | 5.8 | 2.8 | 0.8 | 1.2 |
| Edição de 1 elemento, mediana (ms) | 16.6 | 1.9 | 16.5 | 3.6 | 69.7 | 3.1 | 16.6 | 1.3 |
| Edição de 10 % dos elementos, mediana (ms) | 16.7 | 2.8 | 16.7 | 16.3 | 93.1 | 109.6 | 16.7 | 1.7 |
| Seleção, mediana (ms) | 2.2 | 1.6 | 2.3 | 1.6 | 7.1 | 2.1 | 1.5 | 1.2 |
| Seleção, acertos em 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| Corte, 1º quadro (ms) | 54.5 | 22.2 | 4.8 | 20.0 | 37.6 | 21.8 | 8.3 | 14.7 |
| Seleção após corte, mediana (ms) | 2.3 | 2.1 | 3.0 | 1.6 | 12.1 | 1.7 | 2.0 | 1.3 |
| Seleção após corte, acertos em 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 | 10 |
| RAM carregado (MB) | 198 | 319 | 162 | 336 | 296 | 460 | 141 | 312 |
| RAM pico (MB) | 199 | 320 | 163 | 338 | 309 | 462 | 141 | 314 |
| RAM descarregado (MB) | 202 | 329 | 167 | 370 | 195 | 694 | 144 | 331 |
| VRAM a mais, carregado (MB) | 169 | 84 | 170 | 93 | 191 | 93 | 177 | 77 |
| VRAM a mais, descarregado (MB) | 176 | 113 | 164 | 122 | 174 | 124 | 173 | 92 |

## Metas provisórias (PLANEJAMENTO 1.2 e 14.4)

| Meta | VTK | three.js |
|---|---|---|
| ~60 quadros/s no conjunto de 10 mil (mediana ≤ 16,7 ms) | cumpre | cumpre |
| Seleção ≤ 100 ms e certa, em todos os conjuntos, antes e depois do corte | cumpre | cumpre |
| Edição → 3D de 1 elemento ≤ 100 ms | cumpre | cumpre |
| Edição → 3D de um pavimento (10 %) ≤ 500 ms | cumpre | cumpre |

## Leitura (proposta para a decisão do ADR-0005)

- **Os dois cumprem as quatro metas** com folga grande na RTX 3070: quadro de 2,5 ms ou menos até 1,2 milhão de
  triângulos, seleção da barra fina em até 12 ms e certa em todos os casos, inclusive depois do corte.
- **Edição no VTK:** os 16,6 ms das edições pequenas são um quadro de 60 Hz (a edição apresenta a imagem com a
  sincronia vertical ligada; o three.js não espera por ela), não custo de desenho. No conjunto de 100 mil o VTK
  sobe a 70 ms por elemento porque reenvia a malha inteira à GPU; o three.js manda só o trecho (3 ms). No
  modelador isso se resolve com um lote por pavimento (cada edição reenvia só o pavimento), o que o ADR-0005 já
  previa.
- **Memória:** o VTK usa 120 a 170 MB de RAM a menos em todos os conjuntos e devolve a memória ao descarregar
  (296 → 195 MB no de 100 mil); o three.js fica com o Chromium (2 a 4 processos) e não devolve (460 → 694 MB).
  O PLANEJAMENTO 14.4 põe a RAM como métrica de aceite, porque o Predator tem 16 GB.
- **Abertura:** o VTK desenha a primeira imagem 1 a 2 s antes (sem o Chromium).
- **Arquitetura:** o VTK roda no processo do Python, sem ponte e numa linguagem só; o three.js exige JavaScript e
  a ponte em cada edição e seleção.
- **Proposta:** VTK, com um lote (ator) por pavimento e por tipo de elemento, para a edição de um elemento
  reenviar só o seu lote. O three.js continua como o visualizador web do G14V, se ele vier a existir.

AGUARDA VALIDAÇÃO: o Eng. Rodrigo aprova o renderer do ADR-0005.
