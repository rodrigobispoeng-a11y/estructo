"""VI.11c: modelo-padrão de GEOMETRIA ESPECIAL da validação Estructo × TQS (pedido do Eng. Rodrigo, 13/12/2026:
«modelos-padrão especiais [...] pilares rotacionados, capitel, variação de seção»). Complementa a obra-padrão
(`tools/obra_padrao_tqs.py`, placar 64 dentro das metas) com o que ela não exercita, só com o que a ponte
(`estructo.tqs.ida` e `tools/tqs_ponte/montar_no_tqs.py`) já leva ao TQS:

- Malha 3 × 2 vãos de 6 m (x 0–18, y 0–12); Fundação (0,00), Piso 1 (3,00), Tipo com 3 repetições (6,00 a 12,00) e
  Cobertura (15,00), pé-direito de 3,00 m.
- Pilares GIRADOS: P2 (borda, 25 × 50) a 30°, P7 (interno, 30 × 60) a 45° e P11 (borda, 25 × 50) a 60°.
- Pilares com VARIAÇÃO DE SEÇÃO: internos 30 × 60 → 30 × 40 a partir do Tipo; P3 40 × 40 → 20 × 40 no Tipo (a inércia
  maior troca de direção); P5 25 × 50 → 25 × 30 no Tipo; os demais de borda 25 × 50 e os cantos 30 × 30.
- Piso 1: laje LISA nervurada bidirecional (fôrma Atex 610 N125 H 25 da obra-padrão, capa 5) só com as vigas de
  borda; CAPITÉIS maciços de 1,80 × 1,80 em torno dos pilares internos P6 e P7 (o P7 girado dentro do capitel).
- Tipo e Cobertura: maciças de 12 e 10 cm com as vigas da malha; VIGAS COM VARIAÇÃO DE SEÇÃO por trecho (V5, y = 6:
  vão central 20 × 60, os outros 15 × 50; V1, y = 0: 1º vão 15 × 40). Alvenaria de 0,50 tf/m nas bordas do Tipo.
- Fundações: sapatas isoladas (aba 60, h 60) sob todos os pilares, giradas com eles.
- Vento como a obra-padrão (V0 30, S1 = S3 = 1, IV, B, Ca 1,30 em y e 1,00 em x, 4 ângulos, sem excentricidade).

Valores redondos em tf. Nada aqui é projeto: são dados de entrada de validação.

Uso: python -m tools.obra_padrao_geo_tqs [destino.estr]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

from estructo.geometria.solidos import contorno_do_pilar, faixa_viga
from estructo.modelo import Criterio, Edificio, Obra, Pavimento, Projeto, arquivo
from estructo.modelo.elementos import CargaAplicada, Laje, NervuraLaje, Pilar, Viga, sincronizar_lances
from estructo.modelo.enchimentos import CriteriosDistribuicao, distribuir
from estructo.modelo.vento import CasoVento
from tools.edificio_teste_tqs import _retangulo
from tools.obra_padrao_tqs import CA_X, CA_Y, CAPA_ATEX, FORMA_ATEX

DESTINO = Path(__file__).resolve().parents[1] / "exemplos" / ("Obra-padrao-geometria-TQS" + arquivo.EXTENSAO)
NOME = "OP Geometria"                         # no TQS: EST-OP-GEOMETRIA
XS = (0.0, 6.0, 12.0, 18.0)                   # m
YS = (0.0, 6.0, 12.0)
TF = 9.80665                                  # kN por tf
ALVENARIA = 0.50                              # tf/m nas vigas de borda do Tipo
CARGAS = {"Piso 1": (0.10, 0.15), "Tipo": (0.10, 0.15), "Cobertura": (0.10, 0.10)}
ESPESSURA = {"Tipo": 0.12, "Cobertura": 0.10}
GIRADOS = {"P2": 30.0, "P7": 45.0, "P11": 60.0}          # graus, anti-horário
CAPITEL = 1.80                                           # m, lado do capitel quadrado
COM_CAPITEL = ("P6", "P7")


def _pilares(e: Edificio, fund: Pavimento, cob: Pavimento, altos: set[str]) -> None:
    n = 0
    for y in YS:
        for x in XS:
            n += 1
            p = Pilar(f"P{n}", x=x, y=y, nasce_pavimento_id=fund.id, morre_pavimento_id=cob.id)
            p.nasce_em = "Pilar, sapata, bloco, tubulão ou cortina"
            p.angulo = math.radians(GIRADOS.get(p.nome, 0.0))
            sincronizar_lances(e, p)
            interno = 0.0 < y < YS[-1] and 0.0 < x < XS[-1]
            canto = x in (XS[0], XS[-1]) and y in (YS[0], YS[-1])
            for lc in p.lances:
                alto = lc.pavimento_id in altos
                if interno:
                    lc.b, lc.h = 0.30, (0.40 if alto else 0.60)
                elif canto:
                    lc.b, lc.h = 0.30, 0.30
                elif p.nome == "P3":                     # 40 × 40 → 20 × 40 (inércia maior troca de direção)
                    lc.b, lc.h = (0.20 if alto else 0.40), 0.40
                elif p.nome == "P5":                     # 25 × 50 → 25 × 30
                    lc.b, lc.h = 0.25, (0.30 if alto else 0.50)
                elif y in (YS[0], YS[-1]):               # borda ao longo de x: lado maior na direção da viga
                    lc.b, lc.h = 0.50, 0.25
                else:
                    lc.b, lc.h = 0.25, 0.50
            e.pilares.append(p)


def _vigas(pav: Pavimento, b: float, h: float, so_borda: bool, alvenaria: bool, secoes: bool) -> None:
    def viga(nome, pontos):
        v = Viga(nome, b=b, h=h, pontos=list(pontos))
        pav.vigas.append(v)
        return v
    linha_x = lambda y: [(x, y) for x in XS]          # noqa: E731 (um ponto em cada pilar: trechos por vão)
    linha_y = lambda x: [(x, y) for y in YS]          # noqa: E731
    borda = [viga("V1", linha_x(YS[0])), viga("V2", linha_x(YS[-1])),
             viga("V3", linha_y(XS[0])), viga("V4", linha_y(XS[-1]))]
    if not so_borda:
        v5 = viga("V5", linha_x(YS[1]))
        for k, x in enumerate(XS[1:-1], start=6):
            viga(f"V{k}", linha_y(x))
        if secoes:
            v5.secoes_trecho = [{"trecho": 1, "b": 0.20, "h": 0.60}]
            borda[0].secoes_trecho = [{"trecho": 0, "b": 0.15, "h": 0.40}]
    if alvenaria:
        for v in borda:
            v.cargas.append(CargaAplicada("Permanente", ALVENARIA * TF))


def _cargas(laje: Laje, chave: str) -> Laje:
    g, q = CARGAS[chave]
    laje.cargas.append(CargaAplicada("Permanente", g * TF))
    laje.cargas.append(CargaAplicada("Variável", q * TF))
    return laje


def _capitel(p: Pilar) -> list[tuple[float, float]]:
    m = CAPITEL / 2
    return _retangulo(p.x - m, p.y - m, p.x + m, p.y + m)


def _laje_lisa(e: Edificio, pav: Pavimento) -> None:
    """Uma laje nervurada só, entre as vigas de borda, apoiada direto nos pilares internos, com os capitéis maciços."""
    contorno = _retangulo(XS[0], YS[0], XS[-1], YS[-1])
    vigas = [faixa_viga(v.pontos[0], v.pontos[-1], v.b) for v in pav.vigas]
    pil = {p.nome: p for p in e.pilares}
    capiteis = [_capitel(pil[n]) for n in COM_CAPITEL]
    pilares = [contorno_do_pilar(p, lc) for p in e.pilares for lc in p.lances if lc.pavimento_id == pav.id]
    # o capitel entra como obstáculo da distribuição (região maciça, sem vazio), como o pilar; fôrma a 5 cm da face do
    # pilar (encostada no P2 girado, o FXEXTME do TQS parou na extração de fôrmas do Piso 1)
    vazios = distribuir(contorno, FORMA_ATEX, 0.0, CriteriosDistribuicao(afastamento_borda=0.05, afastamento_pilar=0.05),
                        vigas=vigas, pilares=pilares + capiteis)
    laje = Laje("L1", contorno=contorno, espessura=CAPA_ATEX + FORMA_ATEX.altura)
    laje.tipo = "Nervurada"
    laje.nervura = NervuraLaje(FORMA_ATEX, CAPA_ATEX, 0.0, 0.0, vazios, capiteis)
    pav.lajes.append(_cargas(laje, "Piso 1"))


def _macicas(pav: Pavimento, chave: str) -> None:
    k = 0
    for x0, x1 in zip(XS, XS[1:]):
        for y0, y1 in zip(YS, YS[1:]):
            k += 1
            pav.lajes.append(_cargas(Laje(f"L{k}", contorno=_retangulo(x0, y0, x1, y1), espessura=ESPESSURA[chave]),
                                     chave))


def _fundacoes(e: Edificio, fund: Pavimento) -> None:
    from estructo.modelo import sapatas as sp
    for k, p in enumerate(e.pilares, start=1):
        fund.sapatas.append(sp.sapata_sob_pilares(e, fund.id, [p.id], "Isolada", aba=0.60, altura=0.60, nome=f"S{k}"))


def obra_geometria() -> Edificio:
    fund = Pavimento("Fundação", 0.0, 0.0, "Fundação")
    piso1 = Pavimento("Piso 1", 3.0, 3.0, "Tipo")
    tipo = Pavimento("Tipo", 6.0, 3.0, "Tipo", repeticoes=3)
    cob = Pavimento("Cobertura", 15.0, 3.0, "Cobertura")
    e = Edificio(NOME, "Residencial", pavimentos=[fund, piso1, tipo, cob])
    _pilares(e, fund, cob, {tipo.id, cob.id})

    _vigas(piso1, 0.15, 0.50, so_borda=True, alvenaria=False, secoes=False)
    _laje_lisa(e, piso1)
    _vigas(tipo, 0.15, 0.50, so_borda=False, alvenaria=True, secoes=True)
    _macicas(tipo, "Tipo")
    _vigas(cob, 0.15, 0.50, so_borda=False, alvenaria=False, secoes=False)
    _macicas(cob, "Cobertura")
    _fundacoes(e, fund)

    e.vento.v0, e.vento.origem_v0 = 30.0, "obra-padrão (isopleta de Cuiabá)"
    e.vento.s1, e.vento.s3, e.vento.categoria, e.vento.classe = 1.0, 1.0, "IV", "B"
    e.vento.excentricidade = 0.0
    e.vento.casos = [CasoVento(math.radians(a), ca=CA_Y if a in (90.0, 270.0) else CA_X)
                     for a in (90.0, 270.0, 0.0, 180.0)]
    return e


def projeto_geometria() -> Projeto:
    e = obra_geometria()
    proj = Projeto(obra=Obra("Obra-padrão de geometria especial (validação TQS)"), edificios=[e])
    proj.criterios.append(Criterio("analise_acoes_horizontais", 1.0, "edifício", e.id))
    proj.criterios.append(Criterio("els_fator_modulo", 1.1, "edifício", e.id))          # como o TQS (D-2603)
    return proj


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    destino = Path(args[0]) if args else DESTINO
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        destino.unlink()
    print(f"Gravado: {arquivo.salvar(projeto_geometria(), destino)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
