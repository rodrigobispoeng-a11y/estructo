## 14/11/2026 — Folha: notas fora, ferro azul, hachura do pilar e afastamento da moldura

Pedidos do Eng. Rodrigo de 14/11/2026 (04h27 UTC, sobre a captura da folha de armaduras), todos nos critérios de pranchas
(grupo «Saída da folha (DXF e PDF)» e «Espaçamento entre detalhes»):

- `notas_dos_detalhes = False`: as NOTAS de cada detalhe (nível «Notas») não saem na folha (`folha.na_folha`). O texto
  «PREVER ARRANQUES» da sapata passou para o nível de cotas, porque é chamada do desenho e não nota.
- `camada_ferro = "FERRO"`, `cor_ferro = 160`: a geometria das barras (níveis de ferro e barras e os ferros do
  documento) vai para a camada FERRO, cor pela camada; os textos dos ferros ficam no nível deles.
- `cor_hachura_pilar = 253`: a hachura do pilar com a cor ACI 253, sem a cor verdadeira; o contorno do pilar em ACI 7.
- PDF: em preto, menos as barras (camada FERRO) e a hachura do pilar, na cor delas (paleta ACI do ezdxf).
- `afastamento_moldura = 10 mm`: a montagem e o primeiro lugar livre ficam a essa distância da moldura (o título do
  primeiro detalhe encostava na margem; a caixa do documento não conta a altura dos textos). Hipótese do valor.

Testes: novos em `test_saida_folha_p7f` (camada FERRO 160, hachura 253, cores do PDF, notas fora) e
`test_folha_p7a::test_afastamento_minimo_da_moldura` (oráculo à mão). Os oráculos de posição de P.7a, P.7c, P.7e e P.7f
passaram de (25, 564) para (35, 554) pelo afastamento novo (pedido do engenheiro, não ajuste ao código); o teste da
redução de escala do caderno usa afastamento 0, porque trata só da escala.

Capturas: `docs/capturas/P7f-folha-armaduras-cores.png` e `P7f-folha-margem-zoom.png`.
Pendências: D-341, D-343, D-344 abertas.
