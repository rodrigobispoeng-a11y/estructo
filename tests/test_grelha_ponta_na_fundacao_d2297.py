"""D-2297 (OBRA-8, 00-TOPO-FUND): na grelha, a viga entre dois blocos apoia no contorno deles, longe dos pilares.

Oráculo: o FOR0002M.GRE do TQS V26 da OBRA-8 (rodada de 11/11/2026; arquivo só na pasta privada). O baldrame V13 (25/60,
eixo em x) vai do contorno do bloco do P13 (3,90 × 5,40 m) ao contorno do bloco do P11 (3,90 × 2,40 m). O TQS põe um nó
com restrição elástica 0,18 m = 0,3·h para dentro de cada bloco (nós 799, em x = 32,828, e 795, em 36,023, com a viga
desenhada de 33,008 a 35,843), com o bloco no lugar da seção do pilar e lance de 1 m. Molas do nó 799 (tf/m e tf·m/rad):
UZ 6,713e7, giro em torno da viga 1,631e8, flexão 3,939e6; do nó 795: 2,984e7, 3,782e7 e 9,180e5. Conferência à mão, com
E = 3,188e6 tf/m² (C40: Ecs = 0,9 × 5600·√40 = 31 876 MPa, com 1 tf = 10 kN):
- P13: E·3,90·5,40 = 6,714e7; E·3,90·5,40³/12 = 1,631e8; E·0,25·3,90³/12 = 3,940e6;
- P11: E·3,90·2,40 = 2,984e7; E·3,90·2,40³/12 = 1,432e7 (viga em x) ou E·2,40·3,90³/12 = 3,782e7 (viga em y).
O bloco do P11 é 2,40 em x por 3,90 em y (o lado de 3,90 fica através da V13): giro 3,782e7, flexão E·0,25·2,40³/12 = 9,18e5."""
import pytest

from estructo.analitico import grelha
from estructo.analitico.solver import snapshot as ss
from estructo.modelo import Edificio, NivelAuxiliar, Pavimento, Projeto
from estructo.modelo import elementos as el

E = 3.188e6


def _gerar(com_blocos: bool = True, com_viga_no_p13: bool = False):
    ed = Edificio("D-2297", "Residencial", pavimentos=[Pavimento("Fundação", 0.0, 3.0, "Fundação"),
                                                      Pavimento("Piso 1", 3.0, 3.0, "Cobertura")])
    fund, _piso = ed.pavimentos
    for nome, x, bx, by in (("P13", 0.0, 3.90, 5.40), ("P11", 5.985, 2.40, 3.90)):
        p = el.Pilar(nome, x=x, y=0.0, nasce_pavimento_id=fund.id, morre_pavimento_id=fund.id, nasce_em=el.APOIOS_PILAR[3])
        el.converter_pilar_antigo(ed, p)
        el.sincronizar_lances(ed, p)
        for lc in p.lances:
            lc.b, lc.h = 0.20, 0.20
        ed.pilares.append(p)
        if com_blocos:
            fund.blocos.append(el.BlocoEstacas("B" + nome[1:], origem=(x, 0.0), pilares=[p.id], contorno=[
                (-bx / 2, -by / 2), (bx / 2, -by / 2), (bx / 2, by / 2), (-bx / 2, by / 2)]))
    fund.vigas.append(el.Viga("V13", b=0.25, h=0.60, pontos=[(1.95, 1.0), (4.785, 1.0)]))
    if com_viga_no_p13:
        fund.vigas.append(el.Viga("V14", b=0.25, h=0.60, pontos=[(0.0, 0.0), (5.985, 0.0)]))
    pr = Projeto(edificios=[ed])
    return pr, ed, grelha.carregada(pr, ed, fund.id, 1)


def _apoios(ed, snap):
    nos, nomes = {n.id: n for n in snap.nos}, {p.id: p.nome for p in ed.pilares}
    return sorted((round(nos[v.no].x, 4), round(nos[v.no].y, 4), nomes[v.origem[0].elemento_id],
                   {(a, b): k for a, b, k in v.mola_regra.coeficientes}) for v in snap.vinculos)


def test_viga_entre_blocos_apoia_neles_com_a_mola_do_bloco():
    _pr, ed, snap = _gerar()
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"]
    (x0, y0, n0, k0), (x1, y1, n1, k1) = _apoios(ed, snap)
    assert (x0, y0, n0) == (pytest.approx(1.95 - 0.3 * 0.60), 1.0, "P13")
    assert (x1, y1, n1) == (pytest.approx(4.785 + 0.3 * 0.60), 1.0, "P11")
    for k, esperado in ((k0, (6.713e7, 1.631e8, 3.939e6)), (k1, (2.984e7, 3.782e7, 9.180e5))):
        assert tuple(E * k[g, g] for g in ("UZ", "RX", "RY")) == pytest.approx(esperado, rel=1e-3)


def test_a_planta_resolve_e_a_carga_chega_aos_blocos():
    _pr, _ed, snap = _gerar()
    pp = next(c for c in snap.casos if c.id.startswith("PP") or "róprio" in getattr(c, "nome", ""))
    r = ss.resolver_snapshot(snap, pp.id)
    # peso da viga inteira, do apoio ao apoio: 25 kN/m³ × 0,25 × 0,60 × (2,835 + 2 × 0,18) ou só o vão desenhado
    total = sum(f[2] for f in r.reacoes.values())
    assert 25 * 0.25 * 0.60 * 2.835 - 0.01 <= total <= 25 * 0.25 * 0.60 * 3.195 + 0.01


def test_sem_bloco_a_viga_segue_sem_apoio():
    _pr, _ed, snap = _gerar(com_blocos=False)
    assert "K3-SEM-APOIO" in {d.codigo for d in snap.diagnosticos}


def test_viga_que_chega_ao_pilar_apoia_so_nele():
    _pr, ed, snap = _gerar(com_viga_no_p13=True)
    v14 = next(v for p in ed.pavimentos for v in p.vigas if v.nome == "V14")
    da_v14 = [d for d in snap.diagnosticos if d.codigo == "K3-APOIO-NA-FUNDACAO" and "V14" in d.mensagem]
    assert v14 and not da_v14
    assert [a[:3] for a in _apoios(ed, snap) if a[1] == 0.0] == [(0.0, 0.0, "P13"), (5.985, 0.0, "P11")]


def _com_vigas(*vigas):
    pr, ed, _snap = _gerar()
    fund = ed.pavimentos[0]
    fund.vigas[:] = vigas
    return ed, fund, pr


def test_duas_vigas_emendadas_sobre_o_bloco_apoiam_cada_uma_sem_elo_entre_os_apoios():
    """No FOR0002M.GRE nenhum par de nós apoiados perto um do outro tem barra entre si. Um elo entre os apoios cruzados
    (0,18 m para cada lado da emenda) daria reações de sinais contrários."""
    ed, fund, pr = _com_vigas(el.Viga("V1", b=0.25, h=0.60, pontos=[(1.0, 1.0), (4.785, 1.0)]),
                              el.Viga("V2", b=0.25, h=0.60, pontos=[(1.0, 1.0), (-6.0, 1.0)]))
    snap = grelha.carregada(pr, ed, fund.id, 1)
    r = ss.resolver_snapshot(snap, "PP")
    assert len(snap.vinculos) == 3 and not [b for b in snap.barras if b.tipo == "elo_rigido"]
    assert all(f[2] > 0 for f in r.reacoes.values())


def test_ponta_que_chega_ao_meio_de_outra_viga_apoia_nela():
    ed, fund, pr = _com_vigas(el.Viga("V14", b=0.25, h=0.60, pontos=[(0.0, 0.0), (5.985, 0.0)]),
                              el.Viga("V20", b=0.20, h=0.40, pontos=[(1.0, 0.0), (1.0, 4.0)]))
    snap = grelha.carregada(pr, ed, fund.id, 1)
    assert [a[:3] for a in _apoios(ed, snap)] == [(0.0, 0.0, "P13"), (5.985, 0.0, "P11")]


def test_viga_do_nivel_auxiliar_nao_apoia_no_bloco():
    pat = el.Viga("V30", b=0.25, h=0.60, pontos=[(1.95, 1.0), (4.785, 1.0)])
    pat.nivel_auxiliar = 1
    ed, fund, pr = _com_vigas(pat)
    fund.niveis_auxiliares.append(NivelAuxiliar(1, -1.5))
    snap = grelha.gerar(pr, ed, fund.id, 1, 1)
    assert not snap.vinculos and "K3-SEM-APOIO" in {d.codigo for d in snap.diagnosticos}


@pytest.mark.parametrize("passa", [0.05, 0.125, 0.20])
def test_canto_em_l_sobre_o_bloco_apoia_as_duas_vigas_nele(passa):
    """As duas pontas passam do cruzamento, dentro do bloco: nenhuma é o meio que segura a outra e não há elo entre elas.
    Reações todas para cima; pela estática, cada trecho reto isolado leva ao bloco perto da metade do seu peso."""
    ed, fund, pr = _com_vigas(el.Viga("V1", b=0.25, h=0.60, pontos=[(1.0 - passa, 1.0), (4.785, 1.0)]),
                              el.Viga("V2", b=0.25, h=0.60, pontos=[(1.0, 1.0 - passa), (1.0, 6.0)]),
                              el.Viga("V3", b=0.25, h=0.60, pontos=[(1.0, 6.0), (6.0, 6.0), (6.0, 1.9)]))
    snap = grelha.carregada(pr, ed, fund.id, 1)
    r = ss.resolver_snapshot(snap, "PP")
    assert len(snap.vinculos) == 4 and all(f[2] > 0 for f in r.reacoes.values())
    # V1, sem ligação com as outras: 25 × 0,25 × 0,60 × (4,785 − 1 + passa + 2 × 0,18) nas suas duas pontas
    da_v1 = sum(r.reacoes[a.no][2] for a in snap.vinculos if (n := {n.id: n for n in snap.nos}[a.no]).y == 1.0 and n.x != 1.0)
    assert da_v1 == pytest.approx(3.75 * (3.785 + passa + 0.36), rel=0.02)


def test_bloco_em_planta_que_nao_e_a_mais_baixa_tem_o_lance_ficticio():
    """Terreno em desnível: o pilar nasce no bloco da planta de cima, sem lance abaixo; a mola é a mesma da planta mais baixa."""
    pr, ed, _snap = _gerar()
    ed.pavimentos.insert(0, Pavimento("Subsolo", -3.0, 3.0, "Fundação"))
    snap = grelha.carregada(pr, ed, ed.pavimentos[1].id, 1)
    assert not [d for d in snap.diagnosticos if d.gravidade == "erro"]
    assert [E * a[3]["UZ", "UZ"] for a in _apoios(ed, snap)] == pytest.approx([6.713e7, 2.984e7], rel=1e-3)
