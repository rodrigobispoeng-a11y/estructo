"""MET.21d (D-3079): o edifício metálico na ida ao TQS, na montagem e na volta.

Oráculos: medidas do catálogo da Gerdau (W 310 × 38,7: 310 × 165 × 5,8 × 9,7 mm; W 200 × 35,9: 201 × 165 × 6,2 × 10,2 mm) passadas a
cm, e fy/fu do ASTM A572 Gr. 50 (345/450 MPa)."""
import contextlib
import json
import math
import os
from types import SimpleNamespace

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
    aviso = next(a for a in d["avisos"] if "só lança perfis I" in a)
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
    pts = [(2 + x * c - y * s, 1 + x * s + y * c) for x, y in pf.contorno_vivo(u)]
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


# --- montagem ---------------------------------------------------------------------------------------------------------
def _modulos():
    import importlib
    import sys
    from pathlib import Path
    pasta = str(Path(__file__).resolve().parents[1] / "tools" / "tqs_ponte")
    if pasta not in sys.path:
        sys.path.insert(0, pasta)
    return importlib.import_module("montar_no_tqs"), importlib.import_module("aco_no_tqs")


def test_plano_poe_o_perfil_antes_de_cada_viga_e_pilar():
    mt, _ = _modulos()
    ops, avisos = mt.plano(pacote(edificio()))
    pares = [(a[1]["nome"], b[0]) for a, b in zip(ops, ops[1:]) if a[0] == "perfil"]
    assert pares == [("W 200 × 35,9", "pilar")] * 2 + [("W 310 × 38,7", "viga")]
    assert any("cadastro dos perfis" in a for a in avisos)
    assert not [op for op in mt.plano(pacote(_concreto()))[0] if op[0] == "perfil"]


def test_montador_grava_nome_aco_e_contorno_girado(monkeypatch):
    from types import SimpleNamespace

    from tests.test_tqs_montar import _Gravador
    mt, aq = _modulos()
    log, textos = [], []
    monkeypatch.setattr(aq, "gravar_texto", lambda f, _p, valor, _c: textos.append((object.__getattribute__(f, "_nome").split(".")[-1], valor)))
    M = SimpleNamespace(Model=lambda: _Gravador(log, "mod"), COLUMNTYPE_N=5, COLUMNTYPE_R=0, COLUMNTYPE_C=3, COLUMNSTART_NASCEDIRT=0,
                        COLUMNSTART_NASCEPIFU=2, COLUMNUSE_COMPRESSAO=0, TPLOAD_CARVIG=0, TYPE_VIGAS=1)
    e = edificio()
    e.pilares[1].angulo = math.pi / 2
    ops = [op for op in mt.plano(pacote(e))[0] if op[0] in ("perfil", "pilar", "viga")]
    ops.append(("viga", "Cobertura", "M1", 2, "", ((0.0, 0.0), (600.0, 0.0)), 14.0, 50.0, 0.0, 0.0, 0.0, ()))       # muro: concreto
    mt.Montador(None, M, log=lambda s: None).modelo(ops)
    assert textos == [("BASME_GEOPIL_SECAONP_DEF", "W 200 x 35,9"), ("BASME_GEOPIL_MATERNP_DEF", "ASTM A572 50 345MPa")] * 2 + [
        ("BASME_GEOVIG_SECAONP_DEF", "W 310 x 38,7"), ("BASME_GEOVIG_MATERNP_DEF", "ASTM A572 50 345MPa"),
        ("BASME_GEOVIG_SECAONP_DEF", ""), ("BASME_GEOVIG_MATERNP_DEF", "")]
    pontos = [c[1] for c in log if c[0].endswith("columnPolygon.Enter")]
    assert len(pontos) == 26 and pontos[0] == pontos[12] == (-8.25, -10.05) and pontos[13] == pytest.approx((10.05, -8.25))
    assert [c[2] for c in log if c[0].endswith("columnGeometry.sectionType")] == [5, 5]


def test_ldf_ganha_as_tabelas_e_a_caixa_das_vigas():
    """Oráculo: a linha do W 310 × 38,7 que o TQS aceitou (A 49,7 cm², Ix 8581 e Iy 727 cm⁴ do catálogo; aqui Ix e Iy das chapas e do
    raio, a menos de 0,1 %) e fy 345 MPa = 34500 tf/m² na convenção do catálogo de materiais dele."""
    _, aq = _modulos()
    perfis = aq.perfis_do_pacote(pacote(edificio()))
    texto = "DEFINE NLISTA\r\n\r\nPROJETO 0\r\n" + _ldf("C", []).replace("\n", "\r\n")
    novo = aq.completar_ldf(texto, perfis)
    linhas = novo.splitlines()
    i = linhas.index("PROJETO 0")
    assert linhas[i + 1] == "TSECOES" and linhas[i + 4:i + 6] == ["FIM", "TMATERIAIS"]
    viga = linhas[i + 2 + [p["nome"] for p in perfis].index("W 310 × 38,7")].split("'")[2].split()
    assert [float(x) for x in viga[1:4]] == pytest.approx([8.581e-5, 7.27e-6, 4.97e-3], rel=1e-3)
    assert viga[4:11] == ["1", "0.580", "31.000", "16.500", "0.970", "16.500", "0.970"]
    assert "'ASTM A572 50 345MPa' 7.850000000 20000000.000000000 7700000.000000000 0.300000000 0.000012000000 34500.000000000" in novo
    assert "V1 S1 16.5/31 SEC 'W 310 x 38,7'" in novo
    assert aq.completar_ldf(novo, perfis) == novo
    from estructo.tqs.ldf import ler_ldf
    assert ler_ldf(aq.completar_ldf(_ldf_com_projeto(), perfis), 9.80665).vigas[0].perfil == "W 310 × 38,7"


def _ldf_com_projeto():
    return "PROJETO 0\n" + _ldf("C", [_pilar(1, 0.0, False), _pilar(2, 600.0, True)])


def test_ldf_com_viga_sem_secao_ou_perfil_estranho_para():
    _, aq = _modulos()
    perfis = aq.perfis_do_pacote(pacote(edificio()))
    with pytest.raises(ValueError, match="viga sem seção no LDF: V9"):
        aq.completar_ldf("PROJETO 0\n  V9 S1 0.0/0.0 NDETALHAR\n", perfis)
    with pytest.raises(ValueError, match="fora do pacote de ida: W 150 x 13,0"):
        aq.completar_ldf("PROJETO 0\n  V1 S1 0.0/0.0 SEC 'W 150 x 13,0'\n", perfis)


def test_formas_por_planta_com_o_ldf_completado(tmp_path):
    _, aq = _modulos()
    perfis = aq.perfis_do_pacote(pacote(edificio()))
    chamadas = []

    def completar(_planta, texto):
        return aq.completar_ldf(texto, perfis)

    def rodar(programa, pasta, entrada=None, saida=None):
        chamadas.append((programa.name, pasta.name))
        if programa.name == "FXEXTME.EXE":
            (pasta / f"{pasta.name}.LDF").write_bytes(_ldf_com_projeto().encode("cp1252"))
        else:
            assert b"TSECOES\r\n" in entrada.read()
            saida.write(b"****** ERRO: Material indefinido" if pasta.name == "Ruim" else b"ok")
        return 1
    for n in ("Fundação", "Cobertura", "Ruim"):
        (tmp_path / n).mkdir()
    assert aq.formas(tmp_path, ["Fundação", "Cobertura"], completar, tmp_path, rodar) is None
    assert chamadas == [(x, n) for n in ("Fundação", "Cobertura") for x in ("FXEXTME.EXE", "FXFORMAS.EXE")]
    assert "Material indefinido" in aq.formas(tmp_path, ["Ruim"], completar, tmp_path, rodar)
    os.utime(tmp_path / "Cobertura" / "Cobertura.LDF", (1, 1))                 # o LDF de uma rodada antiga não serve
    assert "não gravou o LDF" in aq.formas(tmp_path, ["Cobertura"], completar, tmp_path, lambda *a: 1)


def test_formas_sem_perfis_nao_mexe_no_ldf_e_junta_os_erros_de_todas_as_plantas(tmp_path):
    """D-3850: sem perfis o LDF fica como o TQS gravou, a primeira planta com erro não segura as outras, e só a causa aparece."""
    _, aq = _modulos()
    saidas = {"A": b"ok", "B": "****** ERRO: Viga com ZERO nós\r\n****** ERRO: Comando nao reconhecido\r\n",
              "C": "****** ERRO: A área deste pavimento (  1220.32m2 ) excede o limite desta versão:  1000.00m2\r\n"}

    def rodar(programa, pasta, entrada=None, saida=None):
        if programa.name == "FXEXTME.EXE":
            (pasta / f"{pasta.name}.LDF").write_bytes(b"PROJETO 0\r\n")
        else:
            assert entrada.read() == b"PROJETO 0\r\n"
            texto = saidas[pasta.name]
            saida.write(texto if isinstance(texto, bytes) else texto.encode("cp1252"))
        return 1
    for n in saidas:
        (tmp_path / n).mkdir()
    assert aq.formas(tmp_path, ["A"], [], tmp_path, rodar) is None
    b, c = aq.formas(tmp_path, ["B", "A", "C"], [], tmp_path, rodar).splitlines()
    assert b.startswith("B:") and "ZERO nós" in b and "Comando" not in b
    assert c.startswith("C:") and "excede o limite" in c


@pytest.mark.parametrize("erro_das_formas, chamadas", [(None, ["formas", "lote"]), ("B: Viga com ZERO nós", ["formas"])])
def test_planta_a_planta_so_segue_com_o_lote_sem_erro(monkeypatch, tmp_path, erro_das_formas, chamadas):
    """D-3850: de cima para baixo; sem erro o lote segue com as plantas prontas, com erro ele não roda e a mensagem volta."""
    m, aq = _modulos()
    feitas = []
    monkeypatch.setattr(aq, "formas", lambda pasta, plantas, perfis, prog: (
        feitas.append("formas"), erro_das_formas)[1] if (plantas, perfis) == (["Topo", "Base"], []) else "ordem errada")
    monkeypatch.setattr(m, "processar", lambda *a, **k: feitas.append("lote") if k == {"vigas_grelha": True, "plantas_prontas": True}
                        else "opções erradas")
    exec_tqs = type("X", (), {"__file__": str(tmp_path / "TQSExec.py")})
    r = m.processar_planta_a_planta("FXEXTME parou", exec_tqs, "EST-X", tmp_path, ["Base", "Topo"], vigas_grelha=True)
    assert r == (erro_das_formas and f"FXEXTME parou\n{erro_das_formas}")
    assert feitas == chamadas


def test_carga_provisoria_do_pilar_que_nasce_em_viga_e_erro(tmp_path, monkeypatch):
    """D-3850: 4 pilares com 10.000 tf na grelha (40.022,41 tf), sem o cálculo da carga deles, é erro; com ele, ou com 431,60 tf, não."""
    m, _ = _modulos()
    linha = " Somatória de cargas verticais.(barras). {:>9.2f} tf      (só vigas)\r\n"
    for nome, texto in (("Boa", linha.format(431.6)), ("Ruim", linha.format(40022.41)),
                        ("Torre", " ***001 AVISO: Lançando carga de  12000.00 tf      do pilar P  201 na viga V  203\r\n"
                                  + linha.format(12100.0))):
        (tmp_path / nome).mkdir()
        (tmp_path / nome / "GREFOR.LST").write_bytes(texto.encode("cp1252"))
    erro = m.carga_provisoria(tmp_path)
    assert erro.startswith("Ruim:") and "10.000 tf" in erro and "Boa" not in erro and "Torre" not in erro
    monkeypatch.setattr(m, "_vigia", lambda _pasta: contextlib.nullcontext(SimpleNamespace(fechadas=[])))
    tarefa = type("T", (), {"FOLDER_FRAMES": 0, "__init__": lambda self, *a, **k: None})
    exec_tqs = SimpleNamespace(Job=lambda: SimpleNamespace(EnterTask=lambda _t: None, Execute=lambda: None), TaskFolder=tarefa,
                               TaskGlobalProc=tarefa)
    monkeypatch.chdir(tmp_path)
    assert m.processar(exec_tqs, "EST-X", tmp_path, plantas_prontas=True) == erro
    assert m.processar(exec_tqs, "EST-X", tmp_path) is None                    # no lote normal o TQS calcula a carga
    (tmp_path / "Ruim" / "GREFOR.LST").unlink()
    assert m.carga_provisoria(tmp_path) is None


# --- achados da revisão -----------------------------------------------------------------------------------------------
W = "SEC 'W 310 x 38,7' MAT 'ASTM A572 50 345MPa'"


@pytest.mark.parametrize("linha", (f"V1 S1 0.0/0.0 {W} S2 0.0/0.0 DFS 10.00 {W}", f"V1 S1 0.0/0.0 DFS 10.00 EXC -5.00 {W}",
                                   f"V1 S1 0.0/0.0 {W} S2 0.0/0.0 -\n     {W}", f"V1 S1 0.0/0.0 {W} -\n     S2 0.0/0.0 {W} NDETALHAR"))
def test_todos_os_trechos_da_viga_ganham_a_caixa(linha):
    _, aq = _modulos()
    novo = aq.completar_ldf(f"PROJETO 0\n  {linha}\n  V2 S1 20.0/50.0\n", aq.perfis_do_pacote(pacote(edificio())))
    assert "0.0/0.0" not in novo and novo.count("16.5/31") == linha.count("0.0/0.0") and "V2 S1 20.0/50.0" in novo


@pytest.mark.parametrize("linha", (f"V1 S1 0.0/0.0 {W} S2 0.0/0.0 NDETALHAR", f"V1 S1 0.0/0.0 {W} -\n   S2 0.0/0.0\n  V3 S1 20.0/50.0 {W}"))
def test_trecho_sem_secao_para_o_lote(linha):
    _, aq = _modulos()
    with pytest.raises(ValueError, match="viga sem seção no LDF: V1$"):
        aq.completar_ldf(f"PROJETO 0\n  {linha}\n", aq.perfis_do_pacote(pacote(edificio())))


def _atualizar(e, muda, no_estructo=lambda e: None):
    import copy

    from estructo.tqs import atualizar_original as ao
    base = ida.pacote(e)
    montado = copy.deepcopy(e)
    muda(montado)
    no_estructo(e)
    return ao.planejar(e, base, ida.pacote(montado), montado)


def test_perfil_do_tqs_fora_do_catalogo_nao_troca_o_original():
    def muda(m):
        v = m.pavimentos[1].vigas[0]
        v.perfil, v._perfil_tqs = "W 310 × 38,7", "WF 6x15"
        el.sincronizar_perfil(v)
    plano = _atualizar(edificio(viga="W 360 × 44,6"), muda)
    assert plano.diferenca.vazia and any(t == "Fica" and "WF 6x15" in x for t, x in plano.linhas)
    assert any(t == "Aviso" and "WF 6x15" in x for t, x in plano.linhas)


def test_concreto_mudado_no_tqs_e_trocado_por_aco_no_estructo_e_conflito():
    def aco(e):
        v = e.pavimentos[1].vigas[0]
        v.perfil = "W 310 × 38,7"
        el.sincronizar_perfil(v)
    e = edificio(viga="")
    plano = _atualizar(e, lambda m: setattr(m.pavimentos[1].vigas[0], "h", 0.7), aco)
    assert plano.conflitos == 1 and plano.diferenca.vazia


def test_tubo_mudado_no_tqs_fica_com_aviso():
    from estructo.modelo import perfis_metalicos as pf
    tubo = next(p.nome for p in pf.catalogo().values() if p.familia == pf.TUBO_RETANGULAR)

    def muda(m):
        for x in (m.pavimentos[1].vigas[0], m.pilares[0].lances[0]):
            x.perfil, x.b, x.h = "", 0.30, 0.40
    plano = _atualizar(edificio(viga=tubo, pilar=tubo), muda)
    assert plano.diferenca.vazia and sum(t == "Fica" and tubo in x for t, x in plano.linhas) == 2


def test_viga_e_pilar_mistos_avisam_o_que_se_perde():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    circular = ["P1 C 30.0 BASE 0.0,0.0", "P2 C 30.0 BASE 0.0,0.0"]
    em_w = [_pilar(1, 0.0, False), _pilar(2, 600.0, False)]
    f, c = _ldf("F", circular, vigas=False), _ldf("C", em_w)
    meio = _ldf("C", circular).replace("MOR", "CON").replace("V1 S1 0.0/0.0", "V1 S1 20.0/50.0 S2 0.0/0.0").replace("1P1 2P2", "1P1 3N 2P2")
    meio = meio.replace("V1 EIXO", "3 300.0, 0.0\nV1 EIXO")
    plantas = [PlantaTQS(n, t, z, h, ler_ldf(x, 9.80665)) for n, t, z, h, x in (
        ("Fundação", "Fundação", 0.0, 4.0, f), ("Piso", "Tipo", 4.0, 4.0, meio), ("Cobertura", "Cobertura", 8.0, 0.0, c))]
    _, avisos = edificio_de_ldf("Misto", plantas, 25.0)
    assert any("P1: perfil de aço que virou polígono de concreto" in a and "Cobertura (W 200 × 35,9)" in a for a in avisos)
    assert any("V1: trechos de concreto e em perfil" in a for a in avisos)


def test_segunda_secao_do_pilar_em_coordenadas_da_planta(monkeypatch):
    """EST-MET-11: com o contorno em volta da origem a viga da Cobertura ficava sem apoio."""
    from types import SimpleNamespace

    from tests.test_tqs_montar import _Gravador
    mt, aq = _modulos()
    log = []
    monkeypatch.setattr(aq, "gravar_texto", lambda *_: None)
    m = mt.Montador(None, SimpleNamespace(COLUMNTYPE_N=5), log=lambda s: None)
    m._com_aco, m._perfil = True, ida.pacote(edificio())["pilares"][0]["lances"][0]["perfil"]
    m._secao_nova((_Gravador(log, "CreateColumn"), ["Piso"]), 1, "R", 16.5, 20.1, 0.0, (600.0, 400.0), "P3", "Cobertura", "Cobertura")
    pontos = [c[1] for c in log if c[0].endswith("sectionPolig.Enter")]
    assert len(pontos) == 13 and pontos[0] == pytest.approx((591.75, 389.95))
    assert not any(c[0].endswith("ColumnSectionUpdateGeometry") for c in log)


def test_pilar_de_aco_nao_recebe_armadura_dos_desenhos(monkeypatch, tmp_path):
    from types import SimpleNamespace

    from estructo.tqs import armadura_pilares, edificio_pasta
    (tmp_path / "PILAR").mkdir()
    monkeypatch.setattr(armadura_pilares, "mapa_de_pilares", lambda _p: {"P1": tmp_path / "x.dwg"})
    monkeypatch.setattr(armadura_pilares, "ler_pilar", lambda _a: {"ferros": []})
    e = edificio()
    assert edificio_pasta.armaduras_dos_pilares(SimpleNamespace(pasta=tmp_path), e) == []
    e.pilares[0].lances[0].perfil = ""
    assert "armadura de 1 pilar(es)" in edificio_pasta.armaduras_dos_pilares(SimpleNamespace(pasta=tmp_path), e)[0]


# --- MET.21j: perfil U (D-3361) ---------------------------------------------------------------------------------------
# U 12" × 30,80: 30,50 × 7,40, alma 0,72, mesas 1,27 cm. Do eixo da alma ao centro de gravidade, à mão:
# mesas 2 × 6,68 × 1,27 = 16,9672 cm² a 3,70 cm; alma 30,50 × 0,72 = 21,96 cm²; 16,9672 × 3,70 / 38,9272 = 1,612719 cm
CG_U = 1.612719
U_NA_ORIGEM = [(-0.36, -15.25), (7.04, -15.25), (7.04, -13.98), (0.36, -13.98), (0.36, 13.98), (7.04, 13.98), (7.04, 15.25), (-0.36, 15.25)]


def _girado(k, x, y):
    """O contorno do U com a alma em (x; y), a k × 90°."""
    voltas = (lambda u, v: (u, v), lambda u, v: (-v, u), lambda u, v: (-u, -v), lambda u, v: (v, -u))
    return [(x + a, y + b) for a, b in (voltas[k](u, v) for u, v in U_NA_ORIGEM)]


def test_pilar_em_u_vai_com_a_alma_no_no_das_vigas():
    from tools.bench.ida_met21j import com_u
    mt, aq = _modulos()
    d = pacote(com_u())
    assert any(a.startswith("P1, P2, P3, P4: pilar em U") and "até 3,3 cm" in a for a in d["avisos"])
    ops = mt.plano(d)[0]
    nos = ((0.0, 0.0), (600.0, 0.0), (600.0, 400.0), (0.0, 400.0))
    lado = ((CG_U, 0.0), (0.0, CG_U), (-CG_U, 0.0), (0.0, -CG_U))
    pilares = [(perfil[1], op) for perfil, op in zip(ops, ops[1:]) if op[0] == "pilar"]
    for k, ((perfil, op), no, (dx, dy)) in enumerate(zip(pilares, nos, lado, strict=True)):
        assert op[9] == pytest.approx((no[0] + dx, no[1] + dy), abs=1e-5)
        no_tqs = [(x + op[9][0], y + op[9][1]) for x, y in aq.contorno(perfil, op[8])]
        assert [c for q in no_tqs for c in q] == pytest.approx([c for q in _girado(k, *no) for c in q], abs=1e-5)


def test_tabela_do_perfil_u():
    """Tipo 2 e as medidas do U 10" × 22,77 do catálogo; as aspas da polegada param a leitura do LDF."""
    from tools.bench.ida_met21j import com_u
    _, aq = _modulos()
    linhas = aq.tabelas(aq.perfis_do_pacote(pacote(com_u()))).splitlines()
    u = next(x for x in linhas if "U 10pol x 22,77" in x).split("'")[2].split()
    assert [float(x) for x in u[1:4]] == pytest.approx([2.8e-5, 9.51e-7, 2.9e-3], rel=2e-3)
    assert u[4:] == ["2", "0.610", "25.400", "6.604", "1.110", "6.604", "1.110", "0.02277", "0"]
    assert '"' not in "".join(linhas)


def _dois_lances(embaixo, em_cima):
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    plantas = []
    for i, (nome, situacao, linha) in enumerate((("Fundação", "NAS", embaixo), ("Tipo", "CON", embaixo), ("Cobertura", "MOR", em_cima))):
        texto = f"GEOMETRIA\n1 0.0, 0.0\nP1 1 {situacao} NDETALHAR\nFIM\nDIMENSOES\n{linha}\nFIM\nCARGAS CASO 1\nFIM\n"
        plantas.append(PlantaTQS(nome, nome, 4.0 * i, 4.0, ler_ldf(texto, 9.80665)))
    e, avisos = edificio_de_ldf("Volta", plantas, 25.0)
    return e.pilares[0], [a for a in avisos if "ângulo" in a]


def _linha_u(k):
    return "P1 G " + " ".join(f"{a:.6f},{b:.6f};" for a, b in _girado(k, 0.0, 0.0)) + " BASE 0.000000,0.000000 SEC 'U 12pol x 30,80'"


@pytest.mark.parametrize("k", range(4))
def test_lado_da_alma_do_u_sobre_um_perfil_i(k):
    """O I se repete a 180°: sozinho não diz de que lado fica a alma do U do lance de cima (achado da revisão)."""
    p, avisos = _dois_lances(_pilar(1, 0.0, k % 2 == 1), _linha_u(k))
    assert [lc.perfil for lc in p.lances] == ["W 200 × 35,9", 'U 12" × 30,80']
    assert math.degrees(p.angulo) == pytest.approx(90 * k) and not avisos


def test_u_virado_no_lance_de_cima_sai_em_aviso():
    assert not _dois_lances(_linha_u(0), _linha_u(0))[1]
    for k in (1, 2, 3):
        p, avisos = _dois_lances(_linha_u(0), _linha_u(k))
        assert p.angulo == 0.0 and len(avisos) == 1 and "Cobertura" in avisos[0]


def test_volta_do_u_acha_o_catalogo_o_lugar_e_o_angulo():
    from estructo.tqs.importar_ldf import PlantaTQS, edificio_de_ldf
    from estructo.tqs.ldf import ler_ldf
    pilares = [f"P{n} G " + " ".join(f"{a:.6f},{b:.6f};" for a, b in _girado(k, x, 0.0)) + f" BASE {x:.6f},0.000000 SEC 'U 12pol x 30,80'"
               for n, k, x in ((1, 1, 0.0), (2, 2, 600.0))]
    f, c = (ler_ldf(_ldf(n, pilares, vigas=n == "C", sec="U 10pol x 22,77"), 9.80665) for n in "FC")
    e, _ = edificio_de_ldf("Volta", [PlantaTQS("Fundação", "Fundação", 0.0, 4.0, f), PlantaTQS("Cobertura", "Cobertura", 4.0, 0.0, c)], 25.0)
    assert e.pavimentos[1].vigas[0].perfil == 'U 10" × 22,77'
    for p, x, ang in zip(e.pilares, (0.0, 6.0), (math.pi / 2, math.pi), strict=True):
        assert (p.x, p.y, p.angulo) == pytest.approx((x, 0.0, ang), abs=1e-6)
        assert p.lances[0].perfil == 'U 12" × 30,80' and p.lances[0].poligono is None
    lances = [q["lances"][0] for q in pacote(e)["pilares"]]
    assert [q["centro"] for q in lances] == [pytest.approx([0.0, 0.0], abs=1e-4), pytest.approx([600.0, 0.0], abs=1e-4)]


def test_designacoes_do_catalogo_voltam_do_nome_do_tqs():
    from estructo.modelo import perfis_metalicos as pf
    from estructo.tqs import perfis_ldf
    _, aq = _modulos()
    nomes = [p.nome for p in pf.catalogo().values() if p.forma in ("I", "U")]
    assert len(nomes) > 100
    assert [n for n in nomes if perfis_ldf.do_catalogo(aq.nome_do_perfil({"nome": n})) != n] == []
