## 23/12/2026 — PG.57: o processamento global da OBRA-7 cabe na memória

- **Problema:** com o modelo de hoje, o pórtico da OBRA-7 (110 mil nós, 186 mil barras, 645 mil GL, três pórticos em duas
  voltas) chegava a 13,6 GB residentes, ~16 GB com o que foi ao disco; o global morria sem memória na nuvem (16 GB).
- **Resultados em matriz** (`solver/tabela.py`): deslocamentos, reações e esforços de cada caso eram tuplas de
  `numpy.float64` (~40 bytes por número); agora são uma matriz (8 bytes) lida como o dicionário de antes, com os mesmos
  números, tipos e ordem. As chaves são partilhadas entre os casos. Pórtico vivo: 8.467 → 1.731 MB; no arquivo:
  1.383 → 938 MB.
- **Solver:** acima de 200 mil GL só uma fatoração (~1 GB) fica viva por vez; as memórias da geometria e da rigidez guardam
  um resumo da chave e as partes sem repetir; o problema grande recupera os esforços em lotes de 30 mil barras.
- **Hash do snapshot:** calculado por pedaços, sem montar o texto inteiro; os textos guardados têm limite de 128 MB fora
  da transferência das grelhas (eram 0,8 GB).
- **Grelhas:** esperam a 2ª volta (D-2335) num arquivo temporário, fora da memória enquanto a 1ª se resolve; no processo
  principal ficam empacotadas (`GrelhaPronta`); o pórtico vai aos processos das vigas por arquivo, não na fila.
- **Vigas:** a 2ª ordem global das vigas (γz e FAVt dos três pórticos, ~2 GB e minutos) era refeita em cada processo de
  trabalho; agora sai uma vez, no processo do pórtico. As cópias do pórtico nos processos das vigas acompanham a memória
  livre (3, 2 ou nenhuma). Cada viga também relia as 770 mil cargas dos três pórticos para achar os casos
  horizontais; a resposta fica guardada com o pórtico.
- **Cancelar:** com os processos encerrados e uma planta à espera da grelha, o programa podia ficar preso em
  «Cancelando…» (o aviso do executor chamava o próprio executor com a trava dele presa). O mesmo valia para um processo
  morto por falta de memória. Corrigido, com teste que trava no código de antes.
- **Conferência:** todos os números dos três pórticos da OBRA-7 iguais bit a bit aos da main (hash b4237137323ae618).
  Pico do processo do pórtico: 13,6 → 5,3 GB.
- **OBRA-3 (global completo, 2 processos):** 94 vigas iguais (bfd34270a6c2), 139,6 → 129,3 s, pico 1.309 → 1.079 MB.
@@GLOBAL@@
- **Roteiros:** `tools/bench/memoria_processos.py` e `tools/bench/portico_memoria.py`.
