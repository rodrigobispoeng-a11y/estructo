# Formato do arquivo de isopletas da velocidade básica V0 (C.12.3a)

Leitor: `estructo/cargas/isopletas.py` (`ler_isopletas`, `MapaIsopletas.consultar`).

## Por que um arquivo do escritório

A figura das isopletas da NBR 6123 é protegida por direito autoral. Nem a figura nem as linhas
digitalizadas dela entram no repositório público do Estructo. Cada escritório digitaliza as
isopletas do seu exemplar licenciado da norma (por exemplo no QGIS, sobre a figura
georreferenciada) e guarda o arquivo fora do repositório, como o `LAYERST.DAT`. O Estructo só lê
esse arquivo. Os testes do repositório usam um arquivo sintético (`tests/dados/isopletas_sintetico.geojson`),
com linhas e valores inventados sobre uma área no oceano.

## Formato

GeoJSON (RFC 7946), `FeatureCollection`, codificação UTF-8 (marca BOM aceita), até 20 MB,
até 10 000 isopletas e 1 000 000 de pontos.

Membros obrigatórios no topo do arquivo (texto não vazio):

| Membro | Conteúdo |
|---|---|
| `norma` | `"NBR 6123:1988"` ou `"NBR 6123:2023"` (edição de onde as isopletas foram digitalizadas) |
| `fonte` | texto livre: exemplar, figura, página, método de georreferenciamento |
| `digitalizado_por` | quem digitalizou |
| `data` | data da digitalização, `AAAA-MM-DD` |

Membro opcional `crs`: se existir, só WGS84 em graus (`urn:ogc:def:crs:OGC:1.3:CRS84` ou
`EPSG:4326`), que é o que o QGIS grava ao exportar GeoJSON em WGS84. Outros membros são ignorados.

Cada `Feature` é uma isopleta:

- `geometry`: `LineString` ou `MultiLineString`, coordenadas `[longitude, latitude]` em graus
  decimais WGS84 (a ordem é longitude primeiro). Uma terceira coordenada (altitude) é aceita e
  ignorada. Cada linha com pelo menos 2 pontos distintos. Uma isopleta fechada (anel) repete o
  primeiro ponto no fim.
- `properties.v0`: velocidade básica da isopleta em m/s, número maior que zero. Fora de 30 a
  50 m/s (faixa da edição 1988) a leitura dá aviso, não erro.
- `properties.nome`: opcional, rótulo da linha.

Exemplo mínimo (valores inventados):

```json
{
  "type": "FeatureCollection",
  "norma": "NBR 6123:1988",
  "fonte": "Exemplar do escritório, figura das isopletas, georreferenciada no QGIS",
  "digitalizado_por": "Nome de quem digitalizou",
  "data": "2026-11-05",
  "features": [
    {"type": "Feature", "properties": {"v0": 30},
     "geometry": {"type": "LineString", "coordinates": [[10.0, -1.0], [10.0, 1.0]]}}
  ]
}
```

## Recomendações de digitalização

- Estender cada isopleta um pouco além do contorno do país: um ponto cujo ponto mais próximo
  da linha é a extremidade dela fica "fora da cobertura" (sem V0).
- Digitalizar todas as isopletas, inclusive as extremas, e manter o mesmo valor ao longo de
  cada linha.

## Leitura estrita

Qualquer problema de conteúdo (JSON inválido, chave repetida, `NaN`, membro ausente, tipo
errado, coordenada fora da faixa) recusa o arquivo com a lista de problemas, cada um com o
caminho do campo (ex.: `features[3].properties.v0`, `features[2].geometry.coordinates[1][4]`).

## Consulta ponto → V0

Regra conservadora adotada enquanto a norma não for conferida (DUVIDAS D-16): V0 é o maior
valor entre as duas isopletas que cercam o ponto (a mais próxima e a primeira cruzada pelo raio
no sentido oposto a ela). Sobre uma linha (até 1 m), o valor da linha. Nenhum valor (a tela pede
V0 manual) fora da faixa coberta pelas linhas e entre duas isopletas de mesmo valor (interior de
anel fechado ou faixa entre duas linhas distintas de mesmo valor), onde o valor interno é
desconhecido. A interpolação linear pela distância existe
como alternativa, não é o padrão e não é conservadora. Detalhes no cabeçalho do módulo.
