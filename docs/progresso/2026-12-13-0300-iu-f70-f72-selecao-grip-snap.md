## 13/12/2026 — IU.F70/IU.F71/IU.F72 seleção, snap e grip do modelador (M7, M9, M8)

Fatia M7+M8+M9 do 2º diagnóstico de desempenho (RANKING-DESEMPENHO-2026-12-12). Comportamento idêntico ao anterior;
cada pré-filtro só descarta o que o teste exato também descartaria.

### O que mudou

- `estructo_ui/inspector.py`: painel de propriedades guardado pela forma da descrição (LRU de 6). Forma igual à do
  painel na tela: ele fica na rolagem e só os valores mudam; forma guardada: volta do cache (estacionado sob o
  viewport da rolagem, para o `setWidget` não repolir ~250 widgets); `_redefinir` devolve valores, originais,
  habilitação, dicas, estado «alterado» dos rótulos e grupos abertos, igual a um painel novo.
- `estructo_ui/desenho2d/anotacoes.py`: `cadeado_em` pergunta à cena os itens perto do clique
  (`items(rect, IntersectsItemBoundingRect)`), em vez de percorrer os ~8 mil itens.
- `estructo/geometria/snaps.py`: caixas guardadas (numpy) de segmentos, curvas, eixos, médios, centroides e nós;
  `*_perto` filtra pela caixa com margem do raio e mantém a ordem original.
- `estructo/modelo/contorno_lajes.py`: `ajustar_lajes` pula a laje longe das vigas/bordos que o comando mudou
  (antes e depois, com folga de apoio e de ângulo) e que não perdeu viga do contorno; triagem das faixas por lado.

### Conferência

- `tests/test_inspector_painel_guardado_m7.py` (7): painel reaproveitado × painel novo campo a campo, com edições do
  usuário no meio, Cancelar, aplicar só o alterado, limpar, LRU, opções True × 1. Mutações conferidas (sem dica,
  sem marcar original, sem habilitar, sem abrir grupo: o teste falha).
- `tests/test_cadeado_pelo_indice_m7.py`: índice × varredura antiga numa grade de pixels sobre 3 cotas empilhadas.
- `tests/test_ajustar_lajes_perto_m8.py`: comandos aleatórios no edifício-exemplo, ajuste com triagem × sem triagem.
- Snap: 33.600 comparações em 14 pavimentos da OBRA-7 contra o módulo antigo, 0 diferenças; ajuste das lajes:
  ~3.300 comandos em 7 obras, 0 diferenças (roteiros em privado/DESEMPENHO/m7/).

### Medidas (OBRA-7, nuvem, xvfb; P50)

| Ação | Antes | Depois |
|---|---|---|
| Selecionar pilar (GARAGEM) | 111 ms | 37 ms |
| Selecionar viga (GARAGEM) | 91 ms | 34 ms |
| Snap por movimento do mouse | 1,6–6,2 ms | 0,2–0,4 ms |
| Grip de viga (Térreo / Garagem / Tipo-01) | 323 / 324 / 428 ms | 240 / 246 / 286 ms |
| Mover pilar (Garagem / Tipo-01) | 260 / 336 ms | 161 / 178 ms |

### Pendências

- Grip e mover ainda passam de 100 ms pelo custo comum de todo comando: `planta.aplicar` ~120 ms (M3, #1506 e
  seguintes) e a repintura inteira ~55 ms (M1c, placa). Picos de P95 de 100–200 ms na seleção vêm de trabalho de
  fundo (temporizadores, gc, pré-aquecimento do #1507 que roda logo depois do comando quando o mouse não mexe).
- Interseção aparente (desligada por padrão) segue par a par: P95 de 19 ms com todos os modos.
- `tests/test_vista3d_widget.py` falha 1 em 8 no teardown também na main (não é desta fatia).
