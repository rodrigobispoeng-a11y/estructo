# Template de desenho do Tekla (TK.7 metálica e TK.7c concreto)

Gera arquivos de atributos de desenho do Tekla 2025 com o estilo das pranchas do Estructo (`--parte metalica` ou `concreto` gera só uma). Uso:

    python tools/template_tekla.py --ambiente "C:\ProgramData\Trimble\Tekla Structures\2025.0\Environments\Brazil" --destino pasta

O ambiente é só lido. A pasta gerada deriva dos arquivos instalados e **não vai para o repositório**.

## Como os arquivos se ligam

| Desenho | Propriedades | Vistas | Regra de cota | Cota | Folha | Lista |
|---|---|---|---|---|---|---|
| Conjunto | `.ad` | `.vi` (vista e corte) | `.adcd` | `.dim` | `.lay` | `.tpl` |
| Chapa ou peça | `.wd` | `.vi` (vista e corte) | `.wdcd` | `.dim` | `.lay` | `.tpl` |
| Montagem | `.gd` | nas propriedades | nas propriedades | nas propriedades | a do ambiente | |

- São textos `chave valor` em cp1252 com CRLF. O `.lay` é binário: o nome de cada quadro ocupa 256 bytes, e só ele é trocado.
- Ordem de procura do Tekla: modelo, projeto, firma, ambiente. Os atributos vão em `attributes` do modelo; o `.tpl`, na raiz dele.
- `dv.aDrawingViews`: quatro campos por vista, `tipo,liga,rótulo,arquivo .vi` (1 frente, 2 cima, 3 trás, 4 baixo, 5 ponta, 7 corte, 16 3D).
- `aDimensioningPlugins`: `albl_General` é a cotagem integrada, e o nome ao lado é o do `.adcd` ou `.wdcd`.

## Códigos (enumerações de `Tekla.Structures.Drawing` 2025)

- Cota: tipo 1 relativa, 2 acumulada, 3 as duas; unidade 1 mm; formato 1 uma casa quando houver; precisão 10 = 1/10; texto 0 acima da linha, 1 na linha.
- Traço: 1 contínua, 2 tracejada, 4 traço e ponto, 5 pontilhada. Peça: 1 contorno, 8 exata. Parafuso: 1 sólido, 2 símbolo, 8 símbolo por diâmetro, 9 sólido exato.
- Cores: 153 preta, 160 a 165 vermelha, verde, azul, ciano, amarela e magenta, 130 a 133 cinzas, 150 fundo, 152 invisível.
- Seta da cota: número do símbolo em `dimension_arrows.sym` (0 cheia, 1 tique a 45°, 2 ponto).
- Espessura impressa = caneta × `XS_BASE_LINE_WIDTH` (0,1 mm no ambiente Brasil): 2 dá 0,2 mm e 6 dá 0,6 mm, medidos no PDF.
- Marcas: `in_all_views` 0 distribuída, 1 sempre, 3 nenhuma; `OutOfPlane` 1 marca a peça fora do plano da vista (a montagem precisa das duas em 1).
- `label_colour` é a cor do sublinhado do título; 152 não imprime. `vwel.create`: 3 fábrica e obra, 0 nenhuma.

## Comportamento medido no Tekla 2025 (28/12/2026)

- `.tpl`: o `x` do texto e do campo é sempre a esquerda, seja qual for o `justify`; o campo ocupa letras × 0,848 × altura.
- `bulge` do arco é a flecha sobre a corda (0,2071 no quarto de volta), metade do valor do DXF.
- `oncombine = SUM` soma as linhas iguais; `CLOSESUM` não soma.
- `SCALE1` sai vazio numa linha `ASSEMBLY`; `DRAWING.SCALE1` funciona.
- A linha `BOLT` só aparece dentro de uma linha `PART`. Parafuso de obra conta no conjunto que o recebe.
- Fonte: a RomanS sai no PDF sem espessura; a RomanD sai com cerca de 0,2 mm, menos no Ø e no acento do Â. Por isso os furos usam a
  ISOCPEUR, e o acento do cabeçalho é desenhado. As fontes `RomanS_IV25`, `RomanS_IV50` e `Simplex_IV25` viram Arial no PDF.
- O `.tpl` é relido ao reabrir o desenho. Os atributos precisam ser carregados de novo e o desenho, recriado.
- A opção de impressão nova demora a aparecer na lista. O papel «Auto» não serve na A4, daí a opção `ESTRUCTO_A4`.

Peças do teste: `tools/bench/tekla_pecas_de_aco.cs`. Resultado: `docs/duvidas/D-3659.md`.

## Concreto (TK.7c)

| Desenho | Propriedades | Vistas | Regra de cota | Cota | Folha | Lista |
|---|---|---|---|---|---|---|
| Viga e pilar | `.cud` | `.vi` (elevação e corte) | `.viewdim`, `.ShapeDimXml`, `.OverallDimXml` | `.dim` | `.lay` | `.tpl` |
| Fôrmas e fundação | `.gd` | nas propriedades | nas propriedades | nas propriedades | a do ambiente | |

- O conteúdo das marcas é UTF-8 dentro do arquivo cp1252: o «ø» ocupa dois bytes. O Tekla separa os pedaços da marca com um espaço; `<BackSpace/>` o tira.
- `subType` da marca de armadura: 35 nome, 36 aço, 37 bitola, 40 comprimento, 41 quantidade, 42 posição, 45 espaçamento, 92 espaçamento pedido.
  Em cm: `unit="2"` no `Format`. `ContentString1` é a barra solta, 2 o grupo, 3 as marcas juntadas e 4 a tela.
- `visibility_in_groups`: 1 todas, 5 uma no meio. `visibility` 0 mostra e 1 esconde. `representation`: a enumeração oficial menos 1 (a confirmar).
- `.lay` do concreto: a folha `Engenharia`, com a lista de pré-moldados trocada pela tabela de ferros (`ESTRUCTO_Ferros.tpl`).
- `.dwgsetting`: as regras de layers são um XML escapado dentro do outro. `ObjectType` é o nome da classe de `Tekla.Structures.Drawing`
  (`ReinforcementBase`, `DimensionBase`, `MarkBase`, `Part`, `GridLine`, `ViewLabel`, `SectionMarkBase`, `DrawingObject`), e `GroupingStyle`, a parte do
  objeto (`All`, `Lines`, `Fills`, `Text`, `Frame`, `HiddenLines`, `OwnHiddenLines`, `ReferenceLines`, `CenterLines`, `SectionEdgeLines`, `SectionFills`).
- Nos `.tpl`, `find` conta do zero e a linha `REBAR` dá uma barra ou um grupo; `COMBINE` junta as iguais.

Peças do teste: `tools/bench/tekla_pecas_de_concreto.cs`. O que falta confirmar na folha: `docs/duvidas/D-4480.md`.
