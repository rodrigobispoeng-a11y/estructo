"""AS.11c: degraus com cantoneiras de apoio, de chapa dobrada com o espelho e de madeira. As contas de referência estão feitas à mão em cada teste."""
from __future__ import annotations

import math

import numpy as np
import pytest

from estructo.aco import conferencia_modelo, corrimao_na_escada
from estructo.aco import contencao_degraus as cg
from estructo.aco import degraus_da_escada as dc
from estructo.aco import fabricacao as fb
from estructo.aco.conjuntos_soldados import sem_contato
from estructo.aco.ligacoes import Conferencia
from estructo.aco.materiais import aco
from estructo.geometria import pecas_de_aco as pa
from estructo.modelo import comandos as cm
from estructo.modelo import conjuntos_metalicos as cj
from tests import test_escada_com_giro_as11 as giro
from tests import test_escada_metalica_as5 as reta

DE_CANTONEIRA = {"prender": cj.COM_CANTONEIRAS}
TIPOS = {"chapa com cantoneiras": DE_CANTONEIRA, "grade com cantoneiras": {**DE_CANTONEIRA, "degrau": cj.DE_GRADE}, "dobrado soldado": {"prender": cj.SOLDADO, "degrau": cj.DOBRADO},
         "dobrado com cantoneiras": {**DE_CANTONEIRA, "degrau": cj.DOBRADO}, "madeira": {**DE_CANTONEIRA, "degrau": cj.DE_MADEIRA}}
SEM_MAJORAR = {"gama_peso_proprio": 1.0, "gama_permanente": 1.0, "gama_variavel": 1.0, "flecha_viga": 350.0}


def _montada(onde, v):
    if onde == "reta":
        p, e = reta._com_viga()
        return p, e, reta._escada(e, **v)
    p, e = giro._mezanino(graus=10.0 if onde == "viés" else 0.0)
    return p, e, giro._escada(e, **v)


# ---------------------------------------------------------------------------------------------------- geometria
@pytest.mark.parametrize("onde", ["reta", "em U", "viés"])
@pytest.mark.parametrize("tipo", TIPOS)
def test_tudo_encosta_e_todo_parafuso_aperta(tipo, onde):
    _p, e, _c = _montada(onde, TIPOS[tipo])
    assert not sem_contato(e)
    with pa.lendo(e):
        for g in e.parafusos_metalicos:
            assert min(len(q.ids) for q in pa.pegas(e, g)) >= (1 if g.chumbador else 2), g.nome
        assert not [x.nome for x in e.chapas_metalicas if pa.furos_na_borda(e, x)]
    degraus = {x.nome for x in e.chapas_metalicas if ".DG" in x.nome}
    choques = [x for x in conferencia_modelo.conferir(e) if x.tipo == "Choque" and degraus & set(x.nomes) and not any(".CB" in n for n in x.nomes)]
    assert not choques


@pytest.mark.parametrize("tipo", TIPOS)
def test_ultimo_degrau_no_nivel_do_piso(tipo):
    """A longarina chega em nível: nenhum furo na emenda em esquadria."""
    _p, e = reta._com_viga()
    c = reta._escada(e, **TIPOS[tipo], ultimo=True)
    assert not sem_contato(e) and any(k.startswith("LE") for k in c.barras)
    assert not [x for x in conferencia_modelo.conferir(e) if "borda" in x.texto]


def test_cantoneira_a_mao():
    """L 2.1/2" × 3/8" (63,5 mm, furo a 35 mm da quina) embaixo de um piso de 4,75 mm: os parafusos da alma ficam 4,75 + 35 = 39,75 mm abaixo da face do degrau e os do piso,
    a 35 mm da face da longarina."""
    _p, e, c = _montada("reta", DE_CANTONEIRA)
    s, por = reta._resolvida(e, c), {x.id: x for x in (*e.chapas_metalicas, *e.parafusos_metalicos)}
    g = next(x for x in s.degraus if x.k == 4)
    for sufixo, lado in (("E", 1), ("D", -1)):
        assert por[c.criadas[f"DG4{sufixo}"]].perfil == 'L 2.1/2" × 3/8"'
        for q in por[c.criadas[f"P{sufixo}4"]].lugares:
            assert q[2] == pytest.approx(s.O[2] + g.z - 0.03975) and (np.subtract(q, s.O) @ s.w - s.y0) == pytest.approx(lado * s.largura / 2)
        piso = por[c.criadas[f"PI4{sufixo}"]]
        assert piso.classe == "ASTM A325" and len(piso.lugares) == 2
        for q in piso.lugares:
            assert np.subtract(q, s.O) @ s.w - s.y0 == pytest.approx(lado * (s.largura / 2 - 0.035))


def test_chapa_dobrada_a_mao():
    """A chapa de 4,75 mm sobe por trás da frente do degrau de cima. Pela linha média, com raio de 4,75 por dentro e 7,125 no meio, cada dobra tem 7,125·π/2 = 11,19 mm:
    frente − 9,5 + piso reto + espelho − 9,5 + 2 dobras."""
    _p, e, c = _montada("reta", TIPOS["dobrado soldado"])
    s, por = reta._resolvida(e, c), {x.id: x for x in (*e.chapas_metalicas, *e.soldas_metalicas)}
    chapa, t = por[c.criadas["DG4"]], 4.75
    assert not [k for k in c.criadas if k.startswith("DG4") and k != "DG4"] and len(chapa.dobras) == 2
    g, cima = (next(x for x in s.degraus if x.k == k) for k in (4, 5))
    fora = 1000 * (cima.x - g.x) + 2 * t                     # da face da frente à face de trás do espelho, encostado por trás da frente de cima
    alto = 1000 * s.e + t - 2 * t - 1.0                      # do piso (face de baixo) ao alto do espelho, 1 mm antes da dobra de cima
    esperado = (75.0 - 2 * t) + (fora - 4 * t) + (alto - 2 * t) + 2 * 7.125 * math.pi / 2
    ys = [1000 * y for _x, y in chapa.contorno]
    assert max(ys) - min(ys) == pytest.approx(esperado, abs=0.5)
    solda = por[c.criadas["SR4"]]
    assert solda.principal == c.criadas["DG5"] and list(solda.secundarias) == [c.criadas["DG4"]]


def test_escada_de_madeira():
    """Prancha D40 de 60 mm, 750 kg/m³, com o patamar em chapa de aço."""
    _p, e, c = _montada("em U", TIPOS["madeira"])
    por = {x.id: x for x in e.chapas_metalicas}
    comum = por[c.criadas["1.DG4"]]
    assert comum.madeira == "D40" and comum.espessura == 60.0 and not {"1.DG4F", "1.DG4T"} & set(c.criadas)
    assert [x for x in por.values() if ".PT" in x.nome] and not any(x.madeira for x in por.values() if ".PT" in x.nome)
    parafuso = next(x for x in e.parafusos_metalicos if x.id == c.criadas["1.PI4E"])
    assert parafuso.classe == "ASTM A307"


def test_madeira_nas_listas_no_ifc_e_fora_do_corte(tmp_path):
    import ifcopenshell

    from estructo.aplicacoes import exportar_cnc as cnc
    from estructo.bim.exportar_ifc import exportar_edificio
    from estructo.geometria.solidos import Prancha, e_de_aco
    p, e, _c = _montada("reta", TIPOS["madeira"])
    f = fb.fabricacao(e)
    pranchas = [c for c in f.chapas if c.madeira]
    assert pranchas and all(c.prefixo == "MD" and c.rotulo == "Prancha " and c.pintura == 0.0 for c in pranchas)
    comum = max(pranchas, key=lambda c: f.quantas[c])
    s = reta._resolvida(e, e.conjuntos_metalicos[-1])
    assert comum.peso == pytest.approx(750 * (s.largura - 0.002) * (s.p + s.bocel) * 0.060, rel=0.01)
    assert not any("Prancha" in x.descricao or "Madeira" in x.descricao for x in cnc.linhas(e, f=f))
    solidos = [x for c in e.chapas_metalicas if c.madeira for x in pa.solidos_da_chapa(e, c)]
    assert solidos and all(isinstance(x, Prancha) and not e_de_aco(x) for x in solidos)
    caminho = tmp_path / "madeira.ifc"
    exportar_edificio(e, str(caminho), projeto=p)
    materiais = {m.Name: m.Category for m in ifcopenshell.open(str(caminho)).by_type("IfcMaterial")}
    assert materiais["Madeira D40"] == "wood"


@pytest.mark.parametrize("v, texto", [({"degrau": cj.DE_MADEIRA, "prender": cj.PARAFUSADO}, "não existe aqui"), ({"degrau": cj.DOBRADO, "prender": cj.PARAFUSADO}, "não existe aqui"),
                                      ({**DE_CANTONEIRA, "cantoneira": 'L 5" × 1/2"'}, "abas iguais"),
                                      ({"degrau": cj.DOBRADO, "prender": cj.SOLDADO, "espessura": 9.5}, "bocel de pelo menos 19,0 mm")])
def test_recusas(v, texto):
    _p, e = reta._com_viga()
    with pytest.raises((cm.ComandoRecusado, cj.ConjuntoInvalido), match=texto):
        reta._escada(e, **v)


def test_painel_troca_as_opcoes_de_prender(qtbot):
    from estructo_ui.vista_trabalho.macros import PainelMacro
    painel = PainelMacro()
    qtbot.addWidget(painel)
    painel.abrir(cj.ESCADA)
    painel.campos["degrau"].definir_valor(cj.DE_MADEIRA)
    painel.campos["degrau"].escolhaAlterada.emit(cj.DE_MADEIRA)
    assert painel.valores()["prender"] == cj.COM_CANTONEIRAS and painel.valido()


# ---------------------------------------------------------------------------------------------------- madeira
def test_viga_de_madeira_do_livro():
    """Degrau de madeira de escada, IFTO (Palmas, 2023), 5.1.3: folhosa D60, longa duração, classe 2: fd = 0,7 · 0,9 · 60 / 1,4 = 27 MPa. Seção de 5 × 20 cm em pé com
    Md = 8,5 kN·m: σ = 8,5 / (0,05 · 0,20² / 6) = 25,5 MPa, 0,94 do limite. Aqui, 17 kN/m num vão de 2 m dão os 8,5."""
    m = dc.Madeira("D60", cj.UMIDADES[1])
    assert m.fmd() == pytest.approx(27.0)
    c = next(x for x in dc.prancha(m, 50.0, 200.0, 2000.0, 60.0, 0.0, 0.0, 17.0, 0.0, SEM_MAJORAR) if x.titulo == "Flexão da prancha")
    assert c.sd == pytest.approx(25.5) and c.aproveitamento == pytest.approx(0.944, abs=0.001)


def test_prancha_com_a_forca_na_borda_a_mao():
    """300 × 60 mm, D40, classe 2, vão de 1 m, 2,5 kN no meio, na borda da frente, sem majorar.
    Flexão com meia largura: 0,625 kN·m / (150 · 60² / 6 = 90 000 mm³) = 6,94 MPa contra 0,63 · 40 / 1,4 = 18.
    Cisalhamento com a força a 2t = 120 mm do apoio, que leva 0,88 dela: V = 2,2 kN, 1,5 · 2200 / 18 000 = 0,183 MPa; T = 2,2 · 0,15 = 0,33 kN·m, α(5) = 0,291:
    330 000 / (0,291 · 300 · 60²) = 1,050 MPa. Soma 1,233.
    Apoio: 2500 / (150 · 63,5) = 0,262 MPa contra 0,25 · 18 = 4,5.
    Flecha: PL³/48EI = 2500 · 10⁹ / (48 · 14 500 · 5,4·10⁶) = 0,665 mm; giro (T = 0,1875 kN·m em cada metade) T·L/2 / (G·J) = 187 500 · 500 / (906,25 · 0,291 · 300 · 60³) = 0,005486 rad · 150 = 0,823 mm.
    A final, φ = 0,8 e ψ2 = 0,4: 1,488 · 1,32 = 1,964."""
    c = {x.titulo: x for x in dc.prancha(dc.Madeira("D40", cj.UMIDADES[1]), 300.0, 60.0, 1000.0, 63.5, 0.0, 0.0, 0.0, 2.5, SEM_MAJORAR)}
    assert (c["Flexão da prancha"].sd, c["Flexão da prancha"].rd) == (pytest.approx(6.944, abs=0.001), pytest.approx(18.0))
    assert (c["Cisalhamento da prancha"].sd, c["Cisalhamento da prancha"].rd) == (pytest.approx(1.233, abs=0.001), pytest.approx(0.63 * 6 / 1.8))
    assert (c["Apoio da prancha na cantoneira"].sd, c["Apoio da prancha na cantoneira"].rd) == (pytest.approx(0.2625, abs=0.0001), pytest.approx(4.5))
    assert c["Flecha instantânea da prancha"].sd == pytest.approx(1.488, abs=0.002)
    assert c["Flecha final da prancha"].sd == pytest.approx(1.964, abs=0.003)


def test_parafuso_na_madeira_a_mao():
    """Arruela de 3 · 12,7 = 38,1 mm com furo de 14,3: π/4 · (38,1² − 14,3²) = 979,5 mm² · 3 · 4,5 MPa = 13,22 kN (EN 1995-1-1, 8.5.2)."""
    assert dc.no_piso_de_madeira(dc.Madeira("D40", cj.UMIDADES[1]), 12.7, 14.3) == pytest.approx(13.223, abs=0.006)


def test_pino_na_madeira_a_mao():
    """Parafuso A307 de 12,7 em prancha D40 de 60 mm, furo a 34 mm da ponta. ρk = 0,85 · 750 = 637,5; fh,k = 0,082 · (1 − 0,127) · 637,5 = 45,64 MPa; My,Rk = 0,3 · 415 · 12,7^2,6 = 92 226 N·mm.
    Esmagamento 0,4 · 45,64 · 60 · 12,7 = 13,91 kN; com a charneira no parafuso, 1,15 · √(2 · 92 226 · 45,64 · 12,7) = 11,89 kN · 0,63 / 1,4 = 5,35 kN.
    A 10 mm da ponta manda o rasgo: 2 · 10 · 60 · 2,1 = 2,52 kN."""
    assert dc.pino("D40", cj.UMIDADES[1], 60.0, 12.7, 415.0, 34.0) == pytest.approx(5.35, abs=0.02)
    assert dc.pino("D40", cj.UMIDADES[1], 60.0, 12.7, 415.0, 10.0) == pytest.approx(2.52)


# ---------------------------------------------------------------------------------------------------- chapa dobrada
def test_secao_dobrada_por_fibras():
    """O Z de 300 mm de piso, 75 de frente e 100 de espelho, de 8 mm (seção toda efetiva): a tensão de um momento em torno da horizontal, resolvida por fibras de 1 mm com o plano
    ε = a + b·y + c·z e sem momento em torno da vertical, dá o mesmo W e a mesma flecha."""
    t, largura, frente, alto = 8.0, 300.0, 75.0, 100.0
    pontos = [(y + 0.5, -z - 0.5) for y in range(300) for z in range(8)] + [(y + 0.5, -z - 0.5) for y in range(8) for z in range(8, 75)]
    pontos += [(292 + y + 0.5, z + 0.5) for y in range(8) for z in range(100)]
    q = np.array(pontos)
    a = np.column_stack([np.ones(len(q)), q])
    plano = np.linalg.solve(a.T @ a, [0.0, 0.0, 1.0])        # ΣN = 0, Σσ·y = 0, Σσ·z = 1
    cantos = [(0.0, 0.0), (0.0, -frente), (t, -frente), (largura - t, alto), (largura, alto), (largura, 0.0), (largura, -t), (0.0, -t)]
    w = 1.0 / max(abs(plano @ (1.0, y, z)) for y, z in cantos)
    i, feito, _passos = dc.degrau_dobrado(largura / 1000, t / 1000, frente / 1000, alto / 1000, aco("ASTM A36"))
    assert feito * 1e9 == pytest.approx(w, rel=0.002)
    assert i * 1e12 == pytest.approx(1.0 / plano[2], rel=0.002)


# ---------------------------------------------------------------------------------------------------- cantoneiras
def _degrau(**v):
    """L 2.1/2" × 3/8" com dois parafusos de 1/2" a 200 mm, piso de 6,35 × 300 mm."""
    base = dict(vao=1.0, largura=300.0, piso=6.35, frente=75.0, t=6.35, inercia=1e-7, lateral=9.525, entre=200.0, parafuso=12.7, gabarito=35.0, aba=63.5, no_piso=("ASTM A325", 10.0))
    return cg.Degrau(**{**base, **v})


def test_ligacao_da_cantoneira_a_mao():
    """M = 0,4 kN·m, 0,2 de lado e 5 kN no parafuso mais carregado. Braço da alavanca: min(35, 63,5 − 35) = 28,5 mm.
    Força no parafuso da alma: (400/2 + 5 · 35) / 28,5 + 200/200 = 14,16 kN.
    Aba: 200 + (5 + 1) · (35 − 4,76) = 381,4 kN·mm em (45 até a ponta + 61,25 − 14,3) = 91,95 mm: 91,95 · 9,525²/4 · 0,25/1,1 = 474,0 kN·mm.
    Alma de 7,1 mm, fy 250: 2π · 7,1²/4 · 0,2273 = 18,0 kN. Piso: 300 · 6,35²/4 · 0,2273 = 687,3 kN·mm. Puxado: 200/28,5 = 7,02 kN."""
    c = {x.titulo: x for x in dc.da_cantoneira(_degrau(), 0.4, 0.2, aco("ASTM A36"), 7.1, 250.0, 5.0, 8.0)}
    assert (c["Flexão da alma da longarina"].sd, c["Flexão da alma da longarina"].rd) == (pytest.approx(14.158, abs=0.002), pytest.approx(17.997, abs=0.01))
    assert (c["Flexão da cantoneira"].sd, c["Flexão da cantoneira"].rd) == (pytest.approx(0.3814, abs=0.0002), pytest.approx(0.4740, abs=0.0002))
    assert (c["Flexão do piso na ligação"].sd, c["Flexão do piso na ligação"].rd) == (pytest.approx(0.4), pytest.approx(0.6873, abs=0.0002))
    assert c["Piso puxado pelo parafuso"].sd == pytest.approx(7.018, abs=0.001)
    # mais 3 kN ao longo do degrau, 1,5 em cada parafuso: 15,66 kN na alma e 381,4 + 1,5 · 30,24 = 426,8 kN·mm na aba
    c = {x.titulo: x for x in dc.da_cantoneira(_degrau(), 0.4, 0.2, aco("ASTM A36"), 7.1, 250.0, 5.0, 8.0, axial=3.0)}
    assert c["Flexão da alma da longarina"].sd == pytest.approx(15.658, abs=0.002) and c["Flexão da cantoneira"].sd == pytest.approx(0.4268, abs=0.0002)


def test_ligacao_da_prancha_a_mao():
    """Prancha de 300 × 60 mm, D40, classe 2: módulo efetivo 0,63 · 14 500 = 9 135 MPa. M = 0,4 kN·m na seção sem os dois furos de 14,3: 400 000 / (271,4 · 60² / 6) = 2,456 MPa."""
    m = dc.Madeira("D40", cj.UMIDADES[1])
    assert m.e_ef == pytest.approx(9135.0)
    d = _degrau(piso=60.0, no_piso=("ASTM A307", 4.4), fmd=m.fmd(), relativa=m.e_ef / 200000.0)
    c = {x.titulo: x for x in dc.da_cantoneira(d, 0.4, 0.0, aco("ASTM A36"), 7.1, 250.0, 5.0, 8.0)}
    assert (c["Flexão da prancha na ligação"].sd, c["Flexão da prancha na ligação"].rd) == (pytest.approx(2.456, abs=0.001), pytest.approx(18.0))
    assert "Flexão do piso na ligação" not in c


def test_carga_vertical_na_cantoneira_a_mao():
    """2,5 kN na borda da frente e 1,5 kN no meio, furos a 40 e 240 mm: no da frente 2,5 · 240/200 + 0,75 = 3,75 kN. Aba: 3,75 · (35 − 4,76) = 113,4 kN·mm."""
    c = {x.titulo: x for x in dc.na_ponta(_degrau(), 2.5, 1.5, [40.0, 240.0], 0.0, (7.1, 400.0), 250.0, aco("ASTM A36"))}
    assert c["Flexão da cantoneira"].sd == pytest.approx(0.1134, abs=0.0001)
    assert c["Pressão no furo do degrau"].sd == pytest.approx(3.75)


def test_piso_puxado_a_mao():
    """6,35 mm de A36 num parafuso de 12,7: 2π · 6,35²/4 · 250/1,1 = 14,40 kN; o puncionamento, 0,6π · 19,05 · 6,35 · 400/1,35 = 67,6 kN, sobra."""
    assert dc.no_piso_de_chapa(6.35, 12.7, aco("ASTM A36")) == pytest.approx(14.395, abs=0.01)


def test_fica_o_quadro_menos_solicitado_e_o_parafuso_passa_em_todos():
    def quadro(aba, parafuso):
        return [Conferencia("Flexão da cantoneira", "", aba, 1.0), Conferencia("Parafuso do degrau", "", parafuso, 1.0), Conferencia("Arruela na madeira", "", parafuso, 1.0)]
    casos = corrimao_na_escada.do_melhor_quadro([quadro(1.3, 0.2), quadro(0.8, 0.5), quadro(0.9, 0.7)])
    assert [x.sd for x in casos if x.titulo == "Flexão da cantoneira"] == [0.8] and max(x.sd for x in casos if x.titulo == "Parafuso do degrau") == 0.7
    assert max(x.sd for x in casos if x.titulo == "Arruela na madeira") == 0.7


# ---------------------------------------------------------------------------------------------------- no processamento
@pytest.mark.parametrize("onde", ["reta", "em U"])
@pytest.mark.parametrize("tipo", TIPOS)
def test_medidas_de_partida_passam_sem_guarda_corpo(tipo, onde):
    p, e, c = _montada(onde, TIPOS[tipo])
    r = giro._verificar(p, e)
    linhas = {x.nome.rpartition("-")[2].rstrip("0123456789"): x for x in r.perfis if x.nome.startswith(c.nome) and ("-DG" in x.nome or "travamento" in x.nome)}
    assert set(linhas) == {"DG", "travamento"}
    casos = [y for x in linhas.values() for y in x.verificacoes]
    assert casos and max(y.aproveitamento for y in casos) <= 1.0
    assert linhas["DG"].aco == ("Madeira D40" if tipo == "madeira" else "ASTM A36")
    assert ("Flexão da prancha" in {y.nome for y in casos}) == (tipo == "madeira")
    assert not [a for a in r.avisos if "ligação do degrau" in a]


@pytest.mark.parametrize("tipo", TIPOS)
def test_a_forca_no_corrimao_passa_pelos_degraus(tipo):
    p, e, c = _montada("em U", {**TIPOS[tipo], "espessura": 6.35, "cantoneira": 'L 3" × 1/2"', "longarina": 'U 12" × 37,00', "diametro": '5/8"', "prancha": 50.0, "madeira": "D60",
                                   "aco": "ASTM A572 Gr. 50" if tipo == "madeira" else "ASTM A36"})
    giro._guarda_corpo(e, c)
    r = giro._verificar(p, e)
    linhas = [x for x in r.perfis if x.nome.endswith("-corrimão")]
    assert len(linhas) == 2 and all("Longarina com a força no corrimão" in {y.nome for y in x.verificacoes} for x in linhas)
    pior = max((y for x in linhas for y in x.verificacoes), key=lambda y: y.aproveitamento)
    assert pior.aproveitamento <= 1.0, (pior.nome, pior.aproveitamento)


@pytest.mark.parametrize("tipo, some", [("chapa com cantoneiras", "DG3E"), ("chapa com cantoneiras", "PI3E"), ("chapa com cantoneiras", "PE3"), ("grade com cantoneiras", "SDG3"),
                                        ("grade com cantoneiras", "SL3E"), ("madeira", "PI3D")])
def test_peca_da_cantoneira_que_falta_avisa(tipo, some):
    p, e, c = _montada("reta", TIPOS[tipo])
    for lista in ("chapas_metalicas", "parafusos_metalicos", "soldas_metalicas"):
        setattr(e, lista, [x for x in getattr(e, lista) if x.id != c.criadas[some]])
    r = giro._verificar(p, e)
    assert [a for a in r.avisos if "degrau" in a and c.nome in a]


def test_volta_do_arquivo(tmp_path):
    from estructo.modelo import arquivo_provisorio as arq
    p, e, _c = _montada("reta", TIPOS["dobrado com cantoneiras"])
    arq.salvar(p, tmp_path / "x.json")
    lido = arq.abrir(tmp_path / "x.json").edificios[0]
    assert lido.conjuntos_metalicos == e.conjuntos_metalicos and lido.chapas_metalicas == e.chapas_metalicas and not sem_contato(lido)
