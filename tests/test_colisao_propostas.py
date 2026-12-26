"""P.4d: proposta de resolução por situação, aplicada com desfazer e nova verificação (PLANEJAMENTO 12.4).

Oráculos à mão; deslocamentos arredondados para cima ao milímetro. Viga 20 × 50 ao longo de x, cobrimento 2,5 cm.
"""
import pytest

from estructo.colisao import barra3d as b3
from estructo.colisao import hospedeiro as hp
from estructo.colisao import ocorrencias as oc
from estructo.colisao import propostas as pr

VIGA = hp.Prisma("V1", contorno=((0, 0), (0.2, 0), (0.2, 0.5), (0, 0.5)), comprimento=4.0,
                 eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))


def _reta(id_, a, b, bitola=10.0, elemento=None, papel="longitudinal"):
    return b3.Barra3D(id=id_, pontos=(a, b), bitola=bitola, elemento=elemento, papel=papel)


def _flat(b):
    return [x for p in b.pontos for x in p]


def test_c3_recua_a_barra_do_que_falta():
    # y = 2,5 cm: cobrimento 20 mm, faltam 5 mm → para dentro (+y) 5 mm: y = 3,0 cm
    b = _reta("N1", (0.05, 0.025, 0.04), (3.95, 0.025, 0.04))
    (o,) = oc.cobrimentos([b], [VIGA])
    p = pr.propor(o, [b], [VIGA])
    assert (p.codigo, p.comando) == ("recuar", "colisao.recuar_barra")
    (novo,) = pr.aplicar([b], p)
    assert _flat(novo) == pytest.approx([0.05, 0.030, 0.04, 3.95, 0.030, 0.04])
    assert [x for x in oc.cobrimentos([novo], [VIGA]) if x.severidade == "grave"] == []


def test_c1_desloca_a_barra_de_bitola_menor():
    # ø10 × ø8 cruzando com eixos a 9 mm; envolventes 11,5 e 9,2 mm → mínimo 10,35 mm; faltam 1,35 → 2 mm.
    # Move a ø8 (B), para longe da A (+z): z = 0,009 + 0,002 = 0,011
    a = _reta("A", (0, 0, 0), (1, 0, 0))
    b = _reta("B", (0.5, -0.5, 0.009), (0.5, 0.5, 0.009), bitola=8.0)
    (o,) = oc.interpenetracoes([a, b])
    p = pr.propor(o, [a, b])
    assert p.codigo == "deslocar" and "2 mm" in p.descricao
    _, nb = pr.aplicar([a, b], p)
    assert nb.pontos[0][2] == pytest.approx(0.011)
    assert oc.interpenetracoes([a, nb]) == []


def test_c2_afasta_do_que_falta():
    # eixos a 3 cm, ø10: livre 20 mm < 22,8 mm; faltam 2,8 → 3 mm; mesmas bitolas → move a de id maior (B) em +y
    a = _reta("A", (0.05, 0.04, 0.04), (3.95, 0.04, 0.04))
    b = _reta("B", (0.05, 0.07, 0.04), (3.95, 0.07, 0.04))
    (o,) = oc.espacamentos([a, b])
    _, nb = pr.aplicar([a, b], pr.propor(o, [a, b]))
    assert nb.pontos[0][1] == pytest.approx(0.073)
    assert oc.espacamentos([a, nb]) == []


def test_c5_encurta_a_ponta_ate_o_cobrimento():
    # de x = −0,10 a 2,0: sai pela ponta x = 0; recuo = cobrimento + raio envolvente = 25 + 5,75 = 30,75 → 31 mm:
    # começa em x = 0,031; corte de 100 + 31 = 131 mm
    b = _reta("N1", (-0.10, 0.04, 0.04), (2.0, 0.04, 0.04))
    (o,) = oc.fora_do_concreto([b], [VIGA])
    p = pr.propor(o, [b], [VIGA])
    assert p.codigo == "encurtar" and "131 mm" in p.descricao
    (novo,) = pr.aplicar([b], p)
    assert _flat(novo) == pytest.approx([0.031, 0.04, 0.04, 2.0, 0.04, 0.04])
    assert oc.verificar([novo], [VIGA]) == []


def test_c4_sem_proposta_automatica():
    barras = [_reta(f"S{i}", (0.1, y, 0.45), (3.9, y, 0.45), 16.0) for i, y in enumerate((0.045, 0.10, 0.155))]
    (o,) = oc.concretagem(barras, [VIGA])
    p = pr.propor(o, barras, [VIGA])
    assert p.codigo == "nenhuma" and p.mudancas == ()


# --- sessão: menu de avisos com aceitar, recusar e desfazer --------------------------------------------------------
PILAR = hp.Prisma("P1", contorno=((0, 0), (0.3, 0), (0.3, 0.3), (0, 0.3)), comprimento=3.5, origem=(0, 0, -3.0))
VX = hp.Prisma("VX", contorno=((0.05, 0), (0.25, 0), (0.25, 0.5), (0.05, 0.5)), comprimento=2.3,
               origem=(-2.0, 0, 0), eixo_u=(0, 1, 0), eixo_v=(0, 0, 1))
VY = hp.Prisma("VY", contorno=((0.05, 0), (0.25, 0), (0.25, 0.5), (0.05, 0.5)), comprimento=2.3,
               origem=(0, 2.3, 0), eixo_u=(1, 0, 0), eixo_v=(0, 0, 1))


def _no():
    vx = [_reta(f"X{i}", (-1.9, y, 0.45), (0.27, y, 0.45), 12.5, "VX") for i, y in enumerate((0.10, 0.20))]
    vy = [_reta(f"Y{i}", (x, 2.2, 0.45), (x, 0.03, 0.45), 10.0, "VY") for i, x in enumerate((0.10, 0.20))]
    return vx + vy


def test_sessao_mostra_o_no_no_lugar_dos_c1_e_desce_a_viga():
    s = pr.SessaoColisao(_no(), [PILAR, VX, VY])
    (item, prop) = s.pendentes()[0]
    assert isinstance(item, oc.NoVigaPilar)
    assert not any(getattr(i, "classe", None) == "C1" for i, _ in s.pendentes())   # os 4 C1 viram o nó
    # descida 12,9375 mm → 13 mm: negativos da VY em z = 0,437; "d ... −13 mm"
    assert prop.codigo == "descer_viga" and "13 mm" in prop.descricao and "d" in prop.descricao
    s.aceitar([0])
    ys = [b for b in s.barras if b.elemento == "VY"]
    assert all(b.pontos[0][2] == pytest.approx(0.437) for b in ys)
    assert oc.nos_viga_pilar(s.barras, s.hospedeiros) == []
    assert s.desfazer() and all(b.pontos[0][2] == pytest.approx(0.45) for b in s.barras)
    assert not s.desfazer()


def test_sessao_recusar_filtrar_e_lote_explicito():
    a = _reta("A", (0.05, 0.04, 0.04), (3.95, 0.04, 0.04), elemento="V1")
    b = _reta("B", (0.05, 0.07, 0.04), (3.95, 0.07, 0.04), elemento="V1")
    c = _reta("C", (0.05, 0.025, 0.40), (3.95, 0.025, 0.40), elemento="V1")       # cobrimento lateral de 20 mm
    s = pr.SessaoColisao([a, b, c], [VIGA])
    classes = sorted(i.classe for i, _ in s.pendentes())
    assert classes == ["C2", "C3"]
    assert [i.classe for i, _ in s.pendentes(classe="C3")] == ["C3"]
    assert s.pendentes(elemento="V9") == []
    s.recusar(next(k for k, (i, _) in enumerate(s.pendentes()) if i.classe == "C2"))
    assert [i.classe for i, _ in s.pendentes()] == ["C3"]
    feitas = s.aceitar([0])                       # só o que foi pedido
    # sobra só o alerta leve do envolvente (30 − 5,75 = 24,25 mm < 25)
    assert len(feitas) == 1 and [(i.classe, i.severidade) for i, _ in s.pendentes()] == [("C3", "leve")]
    assert [b.id for b in s.barras if b.pontos[0][1] == pytest.approx(0.030)] == ["C"]


def test_encurtar_que_nao_cabe_a_dobra_vira_sem_proposta():
    # revisão do P.4d: perna de 8 cm subindo até z = 0,52 (2 cm fora do topo). Encurtar até 0,5 − 0,025 − 0,00575
    # → corte de 51 mm deixa a perna com 29 mm, menos que a tangente da dobra r·tan 45° = 30 mm: sem proposta
    b = b3.Barra3D(id="L", pontos=((0.1, 0.1, 0.44), (3.9, 0.1, 0.44), (3.9, 0.1, 0.52)), bitola=10.0)
    s = pr.SessaoColisao([b], [VIGA])
    (item, prop) = [x for x in s.pendentes() if x[0].classe == "C5"][0]
    assert prop.codigo == "nenhuma" and "curto" in prop.descricao
    k = next(k for k, (i, _) in enumerate(s.pendentes()) if i.classe == "C5")
    assert s.aceitar([k]) == [] and s.historico == []
    # recusar o C5 não esconde nada da mesma barra: o C3 (perna sem cobrimento no topo) continua
    s.recusar(k)
    assert any(i.classe == "C3" and i.mover == "L" for i, _ in s.pendentes())


def test_c1_do_mesmo_par_fora_do_pilar_continua_visivel():
    # revisão do P.4d: a barra Z (de outra viga, sem pilar) cruza X0 e X1 em x = −1,0, longe do pilar: esses C1 não
    # são do nó e ficam na lista; recusado o nó, os 4 C1 do pilar voltam (6 no total)
    vx = [_reta(f"X{i}", (-1.9, y, 0.45), (0.27, y, 0.45), 12.5, "VX") for i, y in enumerate((0.10, 0.20))]
    vy = [_reta(f"Y{i}", (x, 2.2, 0.45), (x, 0.03, 0.45), 10.0, "VY") for i, x in enumerate((0.10, 0.20))]
    perdida = _reta("Z", (-1.0, -0.2, 0.45), (-1.0, 0.4, 0.45), 10.0, "VZ")
    s = pr.SessaoColisao(vx + vy + [perdida], [PILAR, VX, VY])
    c1 = [i for i, _ in s.pendentes() if getattr(i, "classe", None) == "C1"]
    assert [tuple(i.ids) for i in c1] == [("X0", "Z"), ("X1", "Z")]
    s.recusar(next(k for k, (i, _) in enumerate(s.pendentes()) if isinstance(i, oc.NoVigaPilar)))
    s.verificar()
    assert len([i for i, _ in s.pendentes() if getattr(i, "classe", None) == "C1"]) == 6


def test_no_ignora_o_cruzamento_que_nao_colide():
    """P.4e2 (achado na captura): as barras de baixo da VX (z = 0,045) cruzam em planta os negativos da VY (z = 0,45)
    dentro do pilar, longe deles. Não entram no nó, que fica igual ao sem elas: descidas iguais, (14,375 + 11,5)/2 =
    12,9375 mm para cada viga; fica por cima a de negativo mais grosso (VX, ø12,5), desce a VY (2 negativos) e a
    alternativa é a VX descer 12,9 mm (antes da correção, as de baixo davam "VY desce 416,5 mm")."""
    baixo = [_reta(f"XP{i}", (-1.9, y, 0.045), (0.25, y, 0.045), 10.0, "VX") for i, y in enumerate((0.09, 0.21))]
    s = pr.SessaoColisao(_no() + baixo, [PILAR, VX, VY])
    (item, prop) = s.pendentes()[0]
    assert isinstance(item, oc.NoVigaPilar)
    assert all("XP" not in i for par in item.cruzamentos for i in par)
    assert "descer 2 negativo(s) de VY 13 mm" in prop.descricao
    assert item.mensagem.endswith("VX desce 12,9 mm.")
