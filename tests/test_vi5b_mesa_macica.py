"""VI.5b (D-1415): no Modelo VI a viga ao lado de laje maciça fica em T, como o TQS V26.

Caso: o edifício de teste da VI.5 (8 × 8 m, pilares de canto 20 × 40, vigas 20 × 50 nas bordas, V6 no Piso 1 e V5 na
Cobertura em y = 4, laje maciça de 12 cm, P5 20 × 20 nascendo na V6 e morrendo na V5). No FOR0001.POR do TQS a V6 tem
I = 0,1875E-2 = 0,40 × I_T (bf 1,80, hf 0,12) e a V5 0,1472E-2 = 0,40 × I_T (bf 0,80): a redução 0,40 é a do pórtico.

Oráculo (à mão, eixo baricêntrico da seção T; NBR 6118, 14.6.2.2: b1 = 0,1·a):
- V6: o P5 nasce nela, não é apoio: a = 8 m, b1 = 0,80 de cada lado, bf = 1,80.
  A = 0,20·0,50 + 1,60·0,12 = 0,292 m²; ȳ (do topo) = (0,100·0,25 + 0,192·0,06)/0,292 = 0,125068 m;
  I = 0,2·0,5³/12 + 0,100·(0,25 − ȳ)² + 1,6·0,12³/12 + 0,192·(0,06 − ȳ)² = 4,6874E-3 m⁴.
- V5: o P5 é apoio (morre nela): vãos de 4 m com uma ponta contínua, a = 0,75·4 = 3 m, b1 = 0,30, bf = 0,80.
  A = 0,100 + 0,60·0,12 = 0,172; ȳ = (0,025 + 0,072·0,06)/0,172 = 0,170465;
  I = 2,08333E-3 + 0,100·(0,079535)² + 0,6·0,12³/12 + 0,072·(0,110465)² = 3,6809E-3 m⁴.
- Borda (um lado só): a = 8 m, b1 = 0,80, bf = 1,00 → I = 3,9667E-3 m⁴ (TQS 0,1587E-2 = 0,40 × 3,967E-3).
"""
import pytest

from estructo.analitico import cargas, portico
from estructo.modelo import Edificio, Pavimento, Projeto
from estructo.modelo import elementos as el


def _pilar(ed, nome, x, y, nasce, morre, b, h, **kw):
    p = el.Pilar(nome, x=x, y=y, nasce_pavimento_id=nasce.id, morre_pavimento_id=morre.id, **kw)
    el.converter_pilar_antigo(ed, p)
    el.sincronizar_lances(ed, p)
    for lc in p.lances:
        lc.b, lc.h = b, h
    ed.pilares.append(p)


def _edificio(modelo="VI"):
    ed = Edificio("EST-VI5", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                         Pavimento("Piso 1", 3.0, 3.0, "Tipo"),
                                                         Pavimento("Cobertura", 6.0, 3.0, "Cobertura")])
    ed.modelo_estrutural, ed.fck = modelo, 30.0
    proj = Projeto(edificios=[ed])
    fund, piso, cob = ed.pavimentos
    for n, x, y in (("P1", 0, 0), ("P2", 8, 0), ("P3", 0, 8), ("P4", 8, 8)):
        _pilar(ed, n, float(x), float(y), fund, cob, 0.20, 0.40)
    _pilar(ed, "P5", 4.0, 4.0, piso, cob, 0.20, 0.20, nasce_em="Viga")
    for pav, meio in ((piso, "V6"), (cob, "V5")):
        for n, pts in (("V1", [(0., 0.), (8., 0.)]), ("V2", [(0., 8.), (8., 8.)]), ("V3", [(0., 0.), (0., 8.)]),
                       ("V4", [(8., 0.), (8., 8.)]), (meio, [(0., 4.), (8., 4.)])):
            pav.vigas.append(el.Viga(n, b=0.20, h=0.50, pontos=pts))
        pav.lajes += [el.Laje("L1", contorno=[(0., 0.), (8., 0.), (8., 4.), (0., 4.)], espessura=0.12),
                      el.Laje("L2", contorno=[(0., 4.), (8., 4.), (8., 8.), (0., 8.)], espessura=0.12)]
    return proj, ed


def _inercias(modelo):
    proj, ed = _edificio(modelo)
    # D-2315: as contas à mão acima tomam a entre os CENTROS dos pilares (critério 0); com o padrão (eixos efetivos) a
    # V3/V4, com pilares de 0,40 na direção dela, teria a = 7,90. O pórtico da obra-padrão no TQS V26 usa os eixos
    # efetivos (FOR0001.POR, seções 35 e 44 com 0,4440); este edifício no TQS também (D-2319, teste no fim)
    from estructo.modelo import Criterio
    proj.criterios.append(Criterio("portico_mesa_vao_eixo_efetivo", 0.0, "edifício", ed.id))
    nomes = {v.id: f"{pav.nome}:{v.nome}" for pav in ed.pavimentos for v in pav.vigas}
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    secoes = {x.id: x for x in s.secoes}
    saida = {}
    for b in s.barras:
        o = b.origem[0]
        if b.tipo == "portico" and o.elemento_id in nomes:
            saida.setdefault(nomes[o.elemento_id], set()).add(round(secoes[b.secao_id].iy, 9))
    return saida


@pytest.mark.parametrize("modelo", ["VI", "IV"])
def test_viga_em_t_ao_lado_da_macica(modelo):
    i = _inercias(modelo)
    esperado = {"Piso 1:V6": 4.6874e-3, "Cobertura:V5": 3.6809e-3}
    esperado.update({f"{pav}:{v}": 3.9667e-3 for pav in ("Piso 1", "Cobertura") for v in ("V1", "V2", "V3", "V4")})
    for nome, valor in esperado.items():
        assert len(i[nome]) == 1, nome
        assert next(iter(i[nome])) == pytest.approx(valor, rel=1e-4), nome


def test_bordas_com_o_vao_entre_eixos_efetivos_como_o_tqs():
    """D-2319 (fechada em 20/12/2026): com o padrão da D-2315 (ℓ entre os eixos efetivos, 14.6.2.4) as bordas saem com
    bf 1,00 onde o pilar de canto tem 0,20 na direção da viga (eixo efetivo = centro: ℓ = 8,00) e 0,99 onde tem 0,40
    (face − mín(0,20; 0,3·0,50) = centro + 0,05 de cada lado: ℓ = 7,90, b1 = 0,79), as duas larguras do FOR0001.POR
    do edifício de teste da VI.5 no TQS V26 («bordas 1,00/0,99», pasta privada VI-modelo/VI5-macica).
    Conta à mão (bf 0,99): A = 0,100 + 0,79·0,12 = 0,1948; ȳ = (0,025 + 0,0948·0,06)/0,1948 = 0,157536;
    I = 2,08333E-3 + 0,100·(0,092464)² + 0,79·0,12³/12 + 0,0948·(0,097536)² = 3,95391E-3 m⁴ (×0,40 = 0,1582E-2)."""
    proj, ed = _edificio("VI")
    nomes = {v.id: f"{pav.nome}:{v.nome}" for pav in ed.pavimentos for v in pav.vigas}
    s = cargas.carregar_portico(proj, ed, portico.gerar(proj, ed))
    secoes = {x.id: x for x in s.secoes}
    i = {}
    for b in s.barras:
        o = b.origem[0]
        if b.tipo == "portico" and o.elemento_id in nomes:
            i.setdefault(nomes[o.elemento_id], set()).add(round(secoes[b.secao_id].iy, 9))
    for pav in ("Piso 1", "Cobertura"):
        for v, valor in (("V1", 3.9667e-3), ("V2", 3.9667e-3), ("V3", 3.95391e-3), ("V4", 3.95391e-3)):
            assert len(i[f"{pav}:{v}"]) == 1, v
            assert next(iter(i[f"{pav}:{v}"])) == pytest.approx(valor, rel=1e-4), f"{pav}:{v}"
