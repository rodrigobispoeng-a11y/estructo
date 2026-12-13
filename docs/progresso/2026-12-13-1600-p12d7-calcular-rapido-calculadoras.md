## 13/12/2026 — P.12d7 Calcular mais rápido nas calculadoras de estaca, bloco e laje

3º ranking de desempenho (13/12), item 11: Calcular da laje 1,1 s, do bloco 0,9 s e da estaca 0,45 s (nuvem).

O que mudou:
- Estaca (`fundacalc/armadura.py`): `_esforcos` (32.769 chamadas por Calcular) usa as faixas do círculo e as barras
  projetadas por ângulo guardadas na `_Secao`, para a soma na primeira faixa tracionada e guarda os (N, M) de cada
  (x, ângulo); as mesmas contas, na mesma ordem. `armar` 140 → 50 ms.
- Bloco (`vista3d_bloco.desenho_adiado`): o Calcular desenhava o 3D na montagem do visualizador e de novo a cada
  escolha reposta (camada, combinação): até 4 quadros; agora 1, com a cena do fim.
- Laje (decisão do Eng. Rodrigo no cartão de 13/12, como o PG.34): o Calcular desenha as plantas com o arranjo rápido
  dos textos (450 → 65 ms no desenho); botão «Otimizar textos» no cabeçalho; «Detalhe DXF» e «Memorial PDF»
  otimizam sozinhos antes de gravar (`Exportador.antes_do_memorial`).

Igualdade (oráculo: o caminho de antes):
- `tests/test_estaca_esforcos_rapidos_item11.py`: a rotina de antes copiada no teste; (N, M) iguais bit a bit em 6
  seções × 4 ângulos × 307 linhas neutras, MRd e a verificação inteira da calculadora (3 cargas) iguais.
- `tests/test_calculadora_bloco_um_quadro_item11.py`: 1 quadro por Calcular (antes 4) e a imagem do 3D igual pixel a
  pixel com as escolhas repostas.
- `tests/test_calculadora_laje_textos_rapidos_item11.py`: planta otimizada = a planta de antes (sem ids), cálculo e
  tabela iguais; o DXF e o memorial otimizam.

Resultado (nuvem, offscreen, coletor do programa instalado, P50 de 9 Calcular, `ui6.py` da 3ª volta):

| Calculadora | Antes | Depois |
|---|---|---|
| Laje | 798 ms | 332 ms |
| Estaca | 262 ms | 189 ms |
| Bloco | 397 ms + 56 depois | 356 ms + 47 depois |

O bloco na nuvem é quase todo o desenho do 3D por software; remedir no notebook. Pendências (fora do item): todas as
calculadoras calculam ao abrir com o exemplo padrão; a punção leva o desenho a DXF e volta a cada Calcular (123 ms);
a estaca faz o mesmo no detalhe (~50 ms).
