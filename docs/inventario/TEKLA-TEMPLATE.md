# Template de desenho do Tekla (TK.7)

Gera arquivos de atributos de desenho do Tekla 2025 com o estilo das pranchas metálicas. Uso:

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
- Espessura impressa = pena × `XS_BASE_LINE_WIDTH` (0,01 mm de fábrica): 20 dá 0,20 mm.

O que falta conferir no Tekla: `docs/duvidas/D-3659.md`.
