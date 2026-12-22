## 13/12/2026 — EM.9 Folha aberta no editor quase na hora

Pedido do Eng. Rodrigo (13/12): abrir uma planta no editor de folhas levava alguns segundos.

Medida (OBRA-7 e OBRA-3, nuvem, até o quadro na tela): 95 % do tempo de abrir uma folha estava em
`desenho_vista.grupo_do_documento` (ler o texto do DXF do documento e desenhá-lo pelo ezdxf em itens do Qt), refeito a
cada aba aberta. Somavam-se o carimbo do template (+0,4 s por folha) e, depois do M10, a montagem dos 509 documentos na
primeira folha (1,85 s).

O que mudou:
- `estructo_ui/folha/desenho_vista.py`: o desenho de cada documento vira um *molde* (itens gravados fora da cena) e
  cada aba recebe uma cópia; guardado por chave do documento, com teto de 600 MB estimados (LRU). Carimbo e tarja do
  template também viram molde. O caminho antigo (`_grupo_pelo_ezdxf`) fica para o que não se copia e como oráculo.
- `estructo_ui/folha/preparo_folhas.py`: linha em segundo plano (baixa prioridade, `estructo.prioridade.ceder`) que,
  1,5 s depois de abrir a obra ou de uma mudança nas folhas, prepara os moldes de todas as folhas (sem as
  perspectivas, que já vêm da tabela `imagens`); para em 80 % do teto. Imagem (QPixmap) só na linha da tela.
- `planta_folha.dxf_do_texto` cede a vez a cada 4.000 linhas quando roda em segundo plano.
- Ligado por padrão; `ESTRUCTO_PREPARO_FOLHAS=0` desliga (os testes desligam).

Resultado (nuvem, xvfb, até o quadro pintado; P50/P95 em segundos, 1 a 8 folhas por tipo):

| Folha (OBRA-7) | main | nova, preparo concluído | nova, sem preparo: 1ª / reabrir |
|---|---|---|---|
| Planta de locação | 3,40 | 0,74 | 2,28 / 0,57 |
| Pilares | 1,39 / 1,87 | 0,37 / 0,51 | 0,74 / 0,44 |
| Fôrmas | 1,94 / 3,72 | 0,53 / 0,85 | 1,45 / 0,49 |
| Vigas | 1,04 / 2,08 | 0,31 / 0,41 | 0,67 / 0,32 |
| Escadas | 0,66 / 0,68 | 0,19 / 0,20 | 0,31 / 0,20 |
| Todas fora as perspectivas | 1,10 / 3,40 | 0,36 / 0,81 | |

OBRA-3: todas fora as perspectivas 1,07/1,53 → 0,36/0,64 s. Preparo em segundo plano: OBRA-7 44 s (501 moldes,
287 MB estimados), OBRA-3 17 s (201 moldes, 76 MB). As perspectivas da OBRA-7 (14–18 s) vêm de um arquivo gravado
antes do EM.4: gravado de novo, a imagem fica na tabela `imagens` e reabre sem render.

Conferência: as 36 folhas da OBRA-3 e as da OBRA-7 com imagens iguais pixel a pixel às da main (sorteio das hachuras
fixado nas duas), com e sem o preparo; DXF e PDF emitidos iguais (fora data e ID). Testes novos em
`tests/test_folha_abre_na_hora_em9.py` (cópia = desenho pelo ezdxf item a item e pixel a pixel, teto, segundo plano,
carimbo uma vez, texto do DXF igual em segundo plano). Roteiros e saídas em `privado/DESEMPENHO/em9/`.

Pendências: os moldes ocupam até ~300 MB estimados na OBRA-7 (teto em `desenho_vista.ORCAMENTO_BYTES`); o restante
da primeira abertura (montar a folha, carimbo, avisos de conflito) fica em 0,2–0,3 s.
