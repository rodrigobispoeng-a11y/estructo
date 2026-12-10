## 10/12/2026 — G14V.6: viewer mais leve e mais rápido em obra grande (parte com o mesmo desenho)

- Casos: OBRA-4 (importada do TQS, 2.568 peças, 295 mil triângulos) e Club House (edifício-exemplo + 5 IFC da
  coordenação, 1,34 milhão de triângulos). Medido no Chromium sem GPU (SwiftShader, 1600 × 900), como a meta O3
  (máquina sem placa de vídeo): `tools/viewer_desempenho/medir.js`.
- Arquivo: a malha das peças ia em base64 por peça (float32 e índices uint32). Agora vai num bloco só, sem perda
  (`viewer.geometria_compacta`): x, y e z de todos os vértices separados (float32) e os índices como diferença do
  anterior com os bytes separados (o mesmo `codificar_indices` dos IFC), tudo em gzip. O viewer desfaz no `abrirGeo`
  (DecompressionStream, já usado pelos IFC da coordenação) e só então roda o resto (script `#viewer-js`).
- Desenho: as peças ficam nos mesmos buffers (cada uma com o seu trecho) e as peças seguidas da mesma cor vão numa
  chamada só, nas faces sem corte (o teste da seção dá «não é seção» com qualquer caixa de peça) e nas arestas; a
  silhueta da peça curva continua logo depois das arestas dela. Mesma ordem de antes: empates de profundidade iguais.
- Abertura: arestas e silhuetas com chave numérica (Map) em vez de texto.
- Igualdade: `tools/viewer_desempenho/comparar.js` + `diff.py` desenham o viewer anterior e o novo em 14 situações
  (início, giro, perto, dentro, topo, de baixo, corte em z, corte em x, seleção, transparência, peças transparentes,
  cor por pavimento, sem arestas, ocultas): 0 pixel diferente nas duas obras.

| Caso | Arquivo | Abertura até o 1º quadro | ms por quadro ao girar |
|---|---|---|---|
| OBRA-4 antes | 9,1 MB | 1,39 s | 193 (5,2 fps) |
| OBRA-4 depois | 1,6 MB | 0,76 s | 169 (5,9 fps) |
| Club House antes | 5,2 MB | 1,94 s | 151 (6,6 fps) |
| Club House depois | 4,7 MB | 1,65 s | 152 (6,6 fps) |

- Club House: o tempo é quase todo dos 1,34 milhão de triângulos dos IFC (já compactados no G14V.13); sem mudar o
  desenho, não há o que tirar dali.
- Testado e descartado: tirar a aresta de costas no vertex shader (ganha 5 ms na OBRA-4 e perde 11 ms no Club
  House); malha indexada nos IFC (só 23 % de vértices repetidos).
- Pendente (muda o desenho, aguarda o ok do Rodrigo, PR próprio): descartar as faces de trás das peças fechadas
  (OBRA-4 169 → 118 ms; some o chuvisco das faces de trás que vazam nas lajes de longe).

### G14V.6b (PR empilhado, aguarda o ok visual do Rodrigo)

- Peça fechada (arestas soldadas, cada uma num sentido em cada face) e com volume positivo, longe o bastante para o
  plano próximo não abri-la: a face de trás é descartada (CULL_FACE) quando não há corte. Teste com oráculo à mão
  (cubo fechado, faces soltas, sem tampa, invertido).
- OBRA-4: 169 → 112 ms por quadro (5,9 → 9,0 fps); Club House: 152 → 134 ms (7,5 fps).
- Muda o desenho em 0,2 % dos pixels, só na borda de pilares e lajes onde a face de trás de uma peça empatava em
  profundidade com outra peça. Capturas lado a lado e mapa das diferenças: G14V6-B-* na pasta viewer/g14v6 do projeto.
