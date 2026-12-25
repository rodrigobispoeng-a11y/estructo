"""MET.21d (D-3079): o edifício metálico na ida ao TQS, na montagem e na volta.

Oráculos: medidas do catálogo da Gerdau (W 310 × 38,7: 310 × 165 × 5,8 × 9,7 mm; W 200 × 35,9: 201 × 165 × 6,2 × 10,2 mm) passadas a
cm, e fy/fu do ASTM A572 Gr. 50 (345/450 MPa)."""
import json
import math

import pytest

from estructo.modelo import Edificio, Pavimento
from estructo.modelo import barras_metalicas as bm
from estructo.modelo import elementos as el
from estructo.modelo import pre_moldado as pm
from estructo.tqs import ida


def edificio(viga="W 310 × 38,7", pilar="W 200 × 35,9", barras=0):
    f, c = Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 4.0, 4.0, "Cobertura")
    e = Edificio("Aço", tipo_estrutura=pm.METALICA, pavimentos=[f, c])
    for k, x in enumerate((0.0, 6.0), 1):
        p = el.Pilar(nome=f"P{k}", x=x, y=0.0, nasce_pavimento_id=f.id, morre_pavimento_id=c.id)
        p.lances = [el.LancePilar(c.id, perfil=pilar)]
        e.pilares.append(p)
    c.vigas.append(el.Viga(nome="V1", pontos=[(0.0, 0.0), (6.0, 0.0)], perfil=viga))
    for k in range(barras):
        e.barras_metalicas.append(bm.BarraMetalica(bm.proximo_nome(e), inicio=(0.0, float(k), 5.0), fim=(6.0, float(k), 5.0),
                                                   perfil="Ue 150 × 60 × 20 × 2,00", funcao="Terça"))
    return e


def pacote(e):
    return json.loads(json.dumps(ida.pacote(e)))


def test_viga_e_pilar_levam_o_perfil_e_o_aco():
    d = pacote(edificio())
    v = next(p for p in d["plantas"] if p["nome"] == "Cobertura")["vigas"][0]["perfil"]
    assert (v["nome"], v["forma"], v["aco"]) == ("W 310 × 38,7", "I", "ASTM A572 Gr. 50")
    assert [v[k] for k in ("h", "b", "tw", "tf", "massa", "fy", "fu")] == pytest.approx([31.0, 16.5, 0.58, 0.97, 38.7, 345, 450])
    for p in d["pilares"]:
        assert [p["lances"][0]["perfil"][k] for k in ("h", "b", "tw", "tf")] == pytest.approx([20.1, 16.5, 0.62, 1.02])
    assert not [a for a in d["avisos"] if "aço" in a or "perfis" in a]


def test_tubo_vai_pela_caixa_com_aviso():
    from estructo.modelo import perfis_metalicos as pf
    tubo = next(p.nome for p in pf.catalogo().values() if p.familia == pf.TUBO_RETANGULAR)
    d = pacote(edificio(pilar=tubo))
    assert "perfil" not in d["pilares"][0]["lances"][0]
    aviso = next(a for a in d["avisos"] if "só recebe perfis I e U" in a)
    assert f"P1 ({tubo}), P2 ({tubo})" in aviso


def test_barras_soltas_ficam_fora_com_aviso():
    avisos = pacote(edificio(barras=14))["avisos"]
    aviso = next(a for a in avisos if "barras de aço fora das plantas" in a)
    assert aviso.startswith("14 ") and "e mais 2" in aviso


def test_edificio_de_concreto_nao_muda():
    d = pacote(_concreto())
    assert "perfil" not in json.dumps(d)


def _concreto():
    e = Edificio("C", pavimentos=[Pavimento("Fundação", 0.0, 1.0, "Fundação"), Pavimento("Cobertura", 4.0, 4.0, "Cobertura")])
    e.pavimentos[1].vigas.append(el.Viga(nome="V1", b=0.2, h=0.5, pontos=[(0.0, 0.0), (6.0, 0.0)]))
    return e


# --- volta: o LDF -----------------------------------------------------------------------------------------------------
def _ldf(planta, pilares, vigas=True, sec="W 310 x 38,7"):
    """LDF escrito à mão no formato do Modelador: viga «0.0/0.0 SEC», pilar «G» com o contorno do perfil já girado (cm)."""
    situacao = "NAS" if planta == "F" else "MOR"
    linhas = ["GEOMETRIA", "1 0.0, 0.0", "2 600.0, 0.0"]
    if vigas:
        linhas.append("V1 EIXO 1P1 2P2")
    linhas += [f"P{k} {k} {situacao} NDETALHAR MAT 'ASTM A572 50 345MPa'" for k in (1, 2)]
    linhas += ["FIM", "DIMENSOES"]
    if vigas:
        linhas.append(f"V1 S1 0.0/0.0 SEC '{sec}' MAT 'ASTM A572 50 345MPa' NDETALHAR")
    linhas += pilares + ["FIM", "CARGAS CASO 1", *(["V1 DIS 0.50"] if vigas else []), "FIM"]
    return "\n".join(linhas) + "\n"


def _pilar(k, x, girado, nome="W 200 x 35,9"):
    b, h, tw, tf = 8.25, 10.05, 0.31, 1.02                       # meia caixa e meia alma; mesa inteira
    i = [(-b, -h), (b, -h), (b, -h + tf), (tw, -h + tf), (tw, h - tf), (b, h - tf), (b, h), (-b, h), (-b, h - tf), (-tw, h - tf),
         (-tw, -h + tf), (-b, -h + tf)]
    pts = [(x - v, u) if girado else (x + u, v) for u, v in i]
    return f"P{k} G " + " ".join(f"{u:.6f},{v:.6f};" for u, v in pts) + f" BASE {x:.6f},0.000000 SEC '{nome}'"


def _importar(**k):
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    pilares = [_pilar(1, 0.0, False), _pilar(2, 600.0, True)]
    pilares = k.pop("pilares", pilares)
    f, c = (ler_ldf(_ldf(n, pilares, vigas=n == "C", **k), 9.80665) for n in "FC")
    return edificio_de_ldf("Volta", [PlantaTQS("Fundação", "Fundação", 0.0, 4.0, f), PlantaTQS("Cobertura", "Cobertura", 4.0, 0.0, c)], 25.0)


def test_volta_le_perfil_e_angulo():
    e, avisos = _importar()
    v = e.pavimentos[1].vigas[0]
    assert (v.perfil, v.b, v.h, v.secoes_trecho) == ("W 310 × 38,7", pytest.approx(0.165), pytest.approx(0.31), [])
    p1, p2 = e.pilares
    for p, x, ang in ((p1, 0.0, 0.0), (p2, 6.0, math.pi / 2)):
        assert [lc.perfil for lc in p.lances] == ["W 200 × 35,9"] and p.lances[0].poligono is None
        assert (p.x, p.y, p.angulo) == pytest.approx((x, 0.0, ang), abs=1e-6)
        assert p.detalhar and p.forma == "Retangular"
    assert e.tipo_estrutura == pm.METALICA
    assert any("ASTM A572 50 345MPa" in a for a in avisos)
    from estructo.modelo import Obra, Projeto, validar
    erros = [q for q in validar(Projeto(obra=Obra("Exemplo", autores=["Autor"]), edificios=[e])) if q.severidade == "ERRO"]
    assert not erros


def test_ida_e_volta_guardam_os_perfis():
    d = pacote(_importar()[0])
    assert d["plantas"][1]["vigas"][0]["perfil"]["nome"] == "W 310 × 38,7"
    assert [(p["lances"][0]["perfil"]["nome"], p["lances"][0]["angulo"]) for p in d["pilares"]] == [
        ("W 200 × 35,9", 0.0), ("W 200 × 35,9", 90.0)]


def test_volta_com_perfil_fora_do_catalogo_avisa():
    e, avisos = _importar(sec="WF 6x15", pilares=[_pilar(1, 0.0, False, "WF 8x10"), _pilar(2, 600.0, False)])
    assert e.pavimentos[1].vigas[0].perfil and any("V1: o perfil WF 6x15 não está no catálogo" in a for a in avisos)
    assert not e.pilares[0].lances[0].perfil and any("P1: o perfil WF 8x10 não está no catálogo" in a for a in avisos)
    assert e.tipo_estrutura != pm.METALICA


def test_contorno_diferente_do_catalogo_nao_vira_perfil():
    e, avisos = _importar(pilares=[_pilar(1, 0.0, False, "W 200 x 46,1"), _pilar(2, 600.0, False)])
    assert not e.pilares[0].lances[0].perfil and any("contorno diferente do catálogo" in a for a in avisos)


@pytest.mark.parametrize("ang", (0, 30, 90, 180, 270))
def test_posicao_do_u_tem_os_quatro_lados(ang):
    from estructo.modelo import perfis_metalicos as pf
    from estructo.tqs import perfis_ldf
    u = next(p for p in pf.catalogo().values() if p.familia == pf.U_LAMINADO)
    c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    pts = [(2 + x * c - y * s, 1 + x * s + y * c) for x, y in pf.contorno(u)]
    centro, achado = perfis_ldf.posicao(u.nome, pts)
    assert centro == pytest.approx((2, 1)) and achado == pytest.approx(ang)


def test_atualizar_pelo_tqs_troca_so_o_perfil_que_mudou():
    import copy

    from estructo.modelo import Projeto
    from estructo.modelo import comandos as cmd
    from estructo.tqs import atualizar_original as ao
    from estructo.tqs import conferir_ida as ci
    e = edificio()
    base = ida.pacote(e)
    montado = copy.deepcopy(e)
    montado.pavimentos[1].vigas[0].perfil = "W 360 × 44,6"
    montado.pilares[1].lances[0].perfil, montado.pilares[1].angulo = "W 250 × 44,8", math.pi / 2
    for x in (montado.pavimentos[1].vigas[0], montado.pilares[1].lances[0]):
        el.sincronizar_perfil(x)
    volta = ida.pacote(montado)
    difs = {(d.elemento, d.campo): (d.origem, d.tqs) for d in ci.conferir(base, volta).diferencas}
    assert difs[("V1", "perfil")] == ("W 310 × 38,7", "W 360 × 44,6")
    plano = ao.planejar(e, base, volta, montado)
    assert plano.conflitos == 0
    proj = Projeto()
    proj.edificios.append(e)
    cmd.Historico(proj).executar(plano.diferenca)
    e = proj.edificios[0]
    assert e.pavimentos[1].vigas[0].perfil == "W 360 × 44,6" and e.pavimentos[1].vigas[0].h == pytest.approx(0.352)
    assert [p.lances[0].perfil for p in e.pilares] == ["W 200 × 35,9", "W 250 × 44,8"]
    assert [p.angulo for p in e.pilares] == pytest.approx([0.0, math.pi / 2])
