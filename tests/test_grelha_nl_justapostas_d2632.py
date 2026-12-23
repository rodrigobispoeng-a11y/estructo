"""VI.11e5 (D-2632, 23/12/2026): a vigota justaposta (barra «T_justaposta») fissura na grelha não linear, como a vigota corrente.
Os oráculos são contas à mão da seção (Gere & Goodno, *Mechanics of Materials*, cap. 6: eixos paralelos e seção transformada; NBR
6118, 17.3.1 e 17.3.2.1.1), sem usar as funções do programa."""
import pytest

from estructo.analitico import els_grelha as eg
from estructo.lajes import hiperestatico as hp
from estructo.tqs import ida
from estructo.vigas import processamento as pr
from tools.obra_padrao_lajes_tqs import projeto_lajes

AE = 210000.0 / 26838.0            # Es/Ecs do C30 (8.2.8, αE = 1,0)
FCT = 0.2896                       # kN/cm²
H, HF, DL = 16.0, 4.0, 2.5                       # cm: h 16, capa 4 e armadura a 2,5 cm da face
MESA = {13.0: 13.0, 11.67: 68.0 / 3.0}          # cm, no FOR0003M.GRE do TQS V26: retângulo com 13; (35 + 33)/3 com 11,67
AS = 0.69                          # cm² embaixo em cada vigota


@pytest.fixture(scope="module")
def modelo():
    proj = projeto_lajes(justapostas=True)
    ed = proj.edificios[0]
    pav = next(p for p in ed.pavimentos if p.nome == "Piso 1")
    proc = pr.resolver_grelha(proj, ed, pav.id)
    return proj, ed, pav, proc.snapshot, hp.qp_de_flecha(proc.combinacoes, proj, ed)


def _propriedades_a_mao(bw):
    """(I homogeneizada no estádio I, Mr, III) no momento positivo (cm⁴ e kN·cm), y a partir da face de cima."""
    bf = MESA[round(bw, 2)]
    a1, a2, at = bw * H, (bf - bw) * HF, (AE - 1.0) * AS
    d = H - DL
    y = (a1 * H / 2 + a2 * HF / 2 + at * d) / (a1 + a2 + at)
    i1 = (bw * H ** 3 / 12 + a1 * (H / 2 - y) ** 2 + (bf - bw) * HF ** 3 / 12 + a2 * (y - HF / 2) ** 2 + at * (d - y) ** 2)
    mr = (1.5 if bf == bw else 1.2) * FCT * i1 / (H - y)                 # 17.3.1: retângulo 1,5; T 1,2
    n = AE * AS                                                          # linha neutra na mesa: bf·x²/2 = n·(d − x)
    x = (-n + (n * n + 2.0 * bf * n * d) ** 0.5) / bf
    assert x < HF
    return i1, mr, bf * x ** 3 / 3 + n * (d - x) ** 2


def test_justaposta_fissura(modelo):
    proj, ed, _pav, snap, qp = modelo
    secoes = {s.id: s for s in snap.secoes}
    justapostas = {b.id: 100.0 * dict(secoes[b.secao_id].dimensoes)["bw"] for b in snap.barras
                   if b.tipo == "grelha_laje" and secoes[b.secao_id].forma == "T_justaposta"}
    assert {round(bw, 2) for bw in justapostas.values()} == {13.0, 11.67}              # 26 cm / 2 e 35 cm / 3
    arm = {bid: eg.ArmaduraBarra(AS / 1e4, 0.0, DL / 100, DL / 100) for bid in justapostas}
    # 1º incremento com a seção íntegra; a rigidez do 2º sai do momento dele, o de metade da carga
    dobro = type(qp)(qp.nome, qp.finalidade, tuple((k, 2.0 * f) for k, f in qp.parcelas), qp.regra)
    meio = eg.resolver_incrementos_tqs(snap, qp, proj, ed, arm, eg.IncrementosTQS(1, 0, 0))[-1].resultado
    final = eg.resolver_incrementos_tqs(snap, dobro, proj, ed, arm, eg.IncrementosTQS(2, 0, 0))[-1]
    assert not [a for a in final.avisos if a.startswith("S4C-SECAO")]
    vistas = {13.0: 0, 11.67: 0}
    for bid, bw in justapostas.items():
        f = meio.esforcos[bid]
        my = max(-f[4], f[10], key=abs)
        i1, mr, i2 = _propriedades_a_mao(bw)
        ma = abs(my) * 100.0
        if (my < 0.0) != (meio.eixos[bid][2][2] > 0.0) or ma <= mr:                      # só os momentos positivos acima do Mr
            continue
        vistas[round(bw, 2)] += 1
        r4 = (mr / ma) ** 4
        bruta = secoes[next(b.secao_id for b in snap.barras if b.id == bid)].iy * 1e8
        assert final.fatores[bid] * bruta == pytest.approx(r4 * i1 + (1.0 - r4) * i2, rel=3e-3)
    assert min(vistas.values()) > 10


def test_ida_leva_os_vaos_macicos(modelo):
    """O pacote do TQS leva os blocos da laje: entre as fileiras, 9 cm na nervura corrente e 26 cm no grupo de duas (L1)."""
    proj, ed, pav, *_ = modelo
    pacote = ida.pacote(ed, proj)
    assert pacote["avisos"] == []
    planta = next(p for p in pacote["plantas"] if p["nome"] == "Piso 1")
    laje = next(x for x in planta["lajes"] if x["nome"] == "L1")
    assert {v["dy"] for v in laje["nervura"]["vazios"]} == {33.0}          # a do ENCHTRE.DAT, não a média 30/33
    ys = sorted({round(v["centro"][1], 3) for v in laje["nervura"]["vazios"]})
    vaos = [round(b - a - 33.0, 3) for a, b in zip(ys, ys[1:])]
    assert vaos.count(26.0) == 1 and set(vaos) == {9.0, 26.0}
