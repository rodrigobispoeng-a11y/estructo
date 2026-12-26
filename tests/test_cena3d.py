"""I.1: sólidos por extrusão (ADR-0006) e a interface Cena3D com renderer nulo (ADR-0005).

Oráculos (cálculo manual, passo a passo nos comentários):
- Centroide do polígono em L pela decomposição em dois retângulos.
- Pilar 20 × 40 cm: área 0,08 m², volume = 0,08 × altura da ocorrência.
- Canto 1 girado 90°: centro local (+b/2, +h/2) = (0,10; 0,20) girado 90° = (−0,20; 0,10).
- Viga em dois trechos, laje com furo e abertura: áreas e centroides pela soma algébrica de retângulos.
- Cotas: pavimento tipo com 2 repetições, ocorrência k na cota c + (k − 1)·h (Edificio.instancias).
"""
import math

import pytest

from estructo.modelo import elementos as el  # noqa: E402
from estructo.cena3d import CaixaCorte, Camera, Cena3D, PlanoCorte, RendererNulo
from estructo.geometria import poligonos as pg
from estructo.geometria.solidos import (
    faixa_viga, retangulo_pilar, solidos_da_laje, solidos_da_viga, solidos_do_edificio, solidos_do_pilar,
)
from estructo.modelo import Edificio, Pavimento
from estructo.modelo import comandos as cm
from estructo.modelo.elementos import Abertura, Laje, Pilar, Viga, sincronizar_lances

APROX = dict(abs=1e-9)


def _edificio():
    terreo = Pavimento("Térreo", 0.0, 3.0, "Térreo")
    tipo = Pavimento("Tipo", 3.0, 2.88, "Tipo", repeticoes=2)
    # D-590: o último lance (5,88 → 8,76) chega a uma planta própria, a Cobertura em 8,76, sem elementos
    e = Edificio("T", "Residencial", pavimentos=[terreo, tipo, Pavimento("Cobertura", 8.76, 2.88, "Cobertura")])
    p = Pilar("P1", x=1.0, y=2.0, nasce_pavimento_id=terreo.id, morre_pavimento_id=tipo.id)
    el.converter_pilar_antigo(e, p)   # D-590: montado na convenção antiga
    sincronizar_lances(e, p)
    for lc in p.lances:
        lc.b, lc.h = 0.20, 0.40
    e.pilares.append(p)
    tipo.vigas.append(Viga("V1", b=0.14, h=0.50, dfs=0.10, pontos=[(0.0, 0.0), (4.0, 0.0), (4.0, 3.0)]))
    laje = Laje("L1", contorno=[(0.0, 0.0), (5.0, 0.0), (5.0, 4.0), (0.0, 4.0)],
                furos=[[(1.0, 1.0), (2.0, 1.0), (2.0, 2.0), (1.0, 2.0)]], espessura=0.12, rebaixo=0.05)
    terreo.lajes.append(laje)
    terreo.aberturas.append(Abertura("A1", laje_id=laje.id, contorno=[(3.0, 1.0), (4.0, 1.0), (4.0, 3.0), (3.0, 3.0)]))
    return e


# --- polígono ---------------------------------------------------------------------------------
def test_centroide_do_poligono_em_l_nos_dois_sentidos():
    # L = retângulo 2×1 (centroide (1; 0,5)) + retângulo 1×2 em x 0..1, y 1..3 (centroide (0,5; 2)); área 4
    # Cx = (2·1 + 2·0,5)/4 = 0,75; Cy = (2·0,5 + 2·2)/4 = 1,25
    l = [(0, 0), (2, 0), (2, 1), (1, 1), (1, 3), (0, 3)]
    for poligono in (l, l[::-1]):
        assert pg.centroide(poligono) == pytest.approx((0.75, 1.25), **APROX)
    with pytest.raises(ValueError):
        pg.centroide([(0, 0), (1, 1), (2, 2)])


# --- pilar ------------------------------------------------------------------------------------
def test_pilar_um_prisma_por_lance_e_por_ocorrencia():
    e = _edificio()
    prismas = solidos_do_pilar(e, e.pilares[0])
    assert [c for p in prismas for c in (p.z0, p.z1)] == pytest.approx([0.0, 3.0, 3.0, 5.88, 5.88, 8.76])
    assert [p.ocorrencia for p in prismas] == [1, 2, 1]      # D-590: a ocorrência da planta de cima (Tipo 1, 2, Cobertura)
    for p in prismas:
        assert p.area_base == pytest.approx(0.08, **APROX)
        assert p.volume == pytest.approx(0.08 * (p.z1 - p.z0), **APROX)
        assert p.centroide == pytest.approx((1.0, 2.0, (p.z0 + p.z1) / 2), **APROX)
    assert len({p.id for p in prismas}) == 3


def test_pilar_rebaixo_na_base_e_desnivel_no_topo():
    e = _edificio()
    p = e.pilares[0]
    p.rebaixo_base, p.desnivel_topo = 0.50, 0.20          # base desce 50 cm; topo desce 20 cm
    prismas = solidos_do_pilar(e, p)
    assert prismas[0].z0 == pytest.approx(-0.50) and prismas[-1].z1 == pytest.approx(8.56)
    assert prismas[1].z1 == pytest.approx(5.88)           # só o último lance muda no topo
    p.altura_fundacao = 1.20                               # preenchida, manda na base (MODELO-ANALITICO 3)
    assert solidos_do_pilar(e, p)[0].z0 == pytest.approx(-1.20)


def test_insercao_no_canto_e_angulo():
    # Centro, sem giro: retângulo de (0,9; 1,8) a (1,1; 2,2)
    assert [c for v in retangulo_pilar(1.0, 2.0, 0.2, 0.4) for c in v] == pytest.approx([0.9, 1.8, 1.1, 1.8, 1.1, 2.2, 0.9, 2.2])
    # Canto 1 sem giro: o ponto de inserção é o canto de x e y mínimos
    assert retangulo_pilar(1.0, 2.0, 0.2, 0.4, 0.0, "Canto 1")[0] == pytest.approx((1.0, 2.0))
    # Canto 3 sem giro: canto de x e y máximos; centro em (0,9; 1,8)
    assert pg.centroide(retangulo_pilar(1.0, 2.0, 0.2, 0.4, 0.0, "Canto 3")) == pytest.approx((0.9, 1.8))
    # Canto 1 girado 90°: centro local (0,1; 0,2) → (−0,2; 0,1) → (0,8; 2,1)
    girado = retangulo_pilar(1.0, 2.0, 0.2, 0.4, math.pi / 2, "Canto 1")
    assert pg.centroide(girado) == pytest.approx((0.8, 2.1), **APROX)
    assert pg.area(girado) == pytest.approx(0.08, **APROX)
    with pytest.raises(ValueError):
        retangulo_pilar(0, 0, 0.2, 0.4, 0.0, "Canto 5")


# --- viga -------------------------------------------------------------------------------------
def test_viga_um_prisma_por_trecho_e_ocorrencia():
    e = _edificio()
    tipo = e.pavimentos[1]
    prismas = solidos_da_viga(e, tipo.vigas[0], tipo.id)
    assert len(prismas) == 4                               # 2 trechos × 2 ocorrências
    t1 = prismas[0]
    # trecho (0,0)→(4,0), b = 0,14 no eixo: x 0..4, y −0,07..0,07 → área 0,56, centroide (2; 0)
    # topo = 3,00 − 0,10 = 2,90; fundo = 2,90 − 0,50 = 2,40; volume = 0,56 × 0,50 = 0,28
    assert t1.area_base == pytest.approx(0.56, **APROX)
    # 10/11/2026 (pedido de 00h16, vértice em esquadria): o trecho é o trapézio (0;−0,07) (4,07;−0,07) (3,93;0,07)
    # (0;0,07), mesma área 0,56. Centroide à mão: retângulo 3,93 × 0,14 (A = 0,5502, x = 1,965, y = 0) + triângulo
    # (3,93;−0,07) (4,07;−0,07) (3,93;0,07) (A = 0,0098, x = 11,93/3, y = −0,07/3):
    # x = (0,5502 × 1,965 + 0,0098 × 3,976667) / 0,56 = 2,000204; y = 0,0098 × (−0,023333) / 0,56 = −0,000408
    assert t1.centroide == pytest.approx((2.000204167, -0.000408333, 2.65), **APROX)
    assert t1.volume == pytest.approx(0.28, **APROX)
    # trecho (4,0)→(4,3): x 3,93..4,07, área 0,42, centroide (4; 1,5)
    # 10/11/2026 (esquadria): (4,07;−0,07) (4,07;3) (3,93;3) (3,93;0,07). À mão: retângulo 0,14 × 2,93 (A = 0,4102,
    # c = (4; 1,535)) + triângulo (3,93;0,07) (4,07;−0,07) (4,07;0,07) (A = 0,0098, c = (12,07/3; 0,07/3)):
    # x = (0,4102 × 4 + 0,0098 × 4,023333) / 0,42 = 4,000544; y = (0,4102 × 1,535 + 0,0098 × 0,023333) / 0,42 = 1,499728
    assert prismas[1].centroide[:2] == pytest.approx((4.000544444, 1.499727778), **APROX)
    # segunda ocorrência do tipo: cota 3 + 2,88 = 5,88; topo 5,78
    assert prismas[2].z1 == pytest.approx(5.78, **APROX)


def test_alinhamento_da_viga_pela_face_e_excentricidade():
    a, b = (0.0, 0.0), (4.0, 0.0)                          # sentido +x: a esquerda é +y
    assert pg.centroide(faixa_viga(a, b, 0.14, "Face superior")) == pytest.approx((2.0, -0.07), **APROX)
    assert pg.centroide(faixa_viga(a, b, 0.14, "Face inferior")) == pytest.approx((2.0, 0.07), **APROX)
    assert pg.centroide(faixa_viga(a, b, 0.14, "Eixo", 0.05)) == pytest.approx((2.0, 0.05), **APROX)
    with pytest.raises(ValueError):
        faixa_viga(a, a, 0.14)


# --- laje -------------------------------------------------------------------------------------
def test_laje_com_furo_e_abertura():
    e = _edificio()
    terreo = e.pavimentos[0]
    [p] = solidos_da_laje(e, terreo.lajes[0], terreo.id, terreo.aberturas)
    # área = 5×4 − 1×1 (furo) − 1×2 (abertura) = 17
    # Cx = (20·2,5 − 1·1,5 − 2·3,5)/17 = 41,5/17; Cy = (20·2 − 1·1,5 − 2·2)/17 = 34,5/17
    # topo = 0 − 0,05 = −0,05; fundo = −0,17; volume = 17 × 0,12 = 2,04
    assert p.area_base == pytest.approx(17.0, **APROX)
    assert p.centroide == pytest.approx((41.5 / 17, 34.5 / 17, -0.11), **APROX)
    assert p.volume == pytest.approx(2.04, **APROX)
    assert len(p.furos) == 2 and p.simplificado


def test_excecao_do_tipo_vale_so_na_ocorrencia():
    from estructo.modelo import pavimento_tipo as pt
    e = _edificio()
    tipo = e.pavimentos[1]
    viga = tipo.vigas[0]
    viga.excecoes = {pt.chave(tipo.id, 2): {"h": 0.60}}
    prismas = solidos_da_viga(e, viga, tipo.id)
    assert [round(p.altura, 9) for p in prismas] == [0.5, 0.5, 0.6, 0.6]


# --- cena -------------------------------------------------------------------------------------
def test_carregar_e_aplicar_so_o_que_mudou():
    e = _edificio()
    r = RendererNulo()
    cena = Cena3D(r)
    cena.carregar(e)
    assert len(r.prismas) == 3 + 4 + 1                     # pilar, viga, laje
    viga = e.pavimentos[1].vigas[0]
    r.chamadas.clear()
    dif = cm.alterar(e, viga.id, b=0.20)
    cm.aplicar(e, dif)
    assert cena.aplicar(dif) == {viga.id}
    assert [c for c, _ in r.chamadas] == ["remover"] * 4 + ["adicionar"] * 4
    assert all(p.area_base == pytest.approx(0.8) for p in cena.por_elemento[viga.id][:1])
    # abertura nova refaz a laje que a hospeda
    terreo = e.pavimentos[0]
    laje = terreo.lajes[0]
    dif = cm.criar(e, Abertura("A2", laje_id=laje.id, contorno=[(0.5, 3.0), (1.0, 3.0), (1.0, 3.5), (0.5, 3.5)]),
                   terreo.id)
    cm.aplicar(e, dif)
    assert laje.id in cena.aplicar(dif)
    assert cena.por_elemento[laje.id][0].area_base == pytest.approx(17.0 - 0.25)


def test_apagar_tira_da_cena_e_da_selecao():
    e = _edificio()
    cena = Cena3D()
    cena.carregar(e)
    viga = e.pavimentos[1].vigas[0]
    assert cena.selecionar([viga.id, "inexistente"]) == frozenset({viga.id})
    dif = cm.apagar(e, [viga.id])
    cm.aplicar(e, dif)
    cena.aplicar(dif)
    assert viga.id not in cena.por_elemento and cena.selecao == frozenset()
    assert cena.renderer.selecao == frozenset()
    assert not any(pid.startswith(viga.id) for pid in cena.renderer.prismas)


def test_corte_horizontal_mantem_o_lado_da_normal():
    e = _edificio()
    cena = Cena3D()
    cena.carregar(e)
    cena.cortar(PlanoCorte((0.0, 0.0, 3.0), (0.0, 0.0, -1.0)))     # mantém z ≤ 3
    # ficam: lance do térreo (0..3), lance do tipo 1 (toca o plano em z = 3), viga 1ª ocorrência (2,40..2,90,
    # 2 trechos) e a laje do térreo; saem o lance da 2ª ocorrência e a viga da 2ª ocorrência
    ids = sorted(p.id for p in cena.visiveis())
    assert len(ids) == 2 + 2 + 1
    assert cena.renderer.corte == cena.corte
    cena.cortar(None)
    assert len(cena.visiveis()) == 8


def test_enquadrar_centra_na_caixa_do_modelo():
    e = _edificio()
    cena = Cena3D()
    cena.carregar(e)
    # caixa: x 0..5 (laje), y −0,07 (viga) .. 4 (laje), z −0,17 (laje) .. 8,76 (pilar)
    cam = cena.enquadrar()
    assert cam.alvo == pytest.approx((2.5, (4.0 - 0.07) / 2, (8.76 - 0.17) / 2), **APROX)
    diagonal = math.dist((0, -0.07, -0.17), (5, 4, 8.76))
    assert math.dist(cam.posicao, cam.alvo) == pytest.approx(1.5 * diagonal, **APROX)
    assert cena.renderer.camera == cam
    assert cam.escala_ortogonal == pytest.approx(1.1 * diagonal)
    cena.camera = Camera(posicao=cam.alvo, alvo=cam.alvo)            # câmera sobre o alvo
    assert math.dist(cena.enquadrar().posicao, cam.alvo) == pytest.approx(1.5 * diagonal)
    vazia = Cena3D()
    assert vazia.enquadrar() == Camera()


def test_enquadrar_recua_ate_a_peca_esbelta_em_pe_caber():
    """Contas à mão, com a folga de 1,2. Peça 1 × 1 × 20 vista de frente (de −y), campo de 30°: o canto mais exigente
    está a 0,5 m para o lado da câmera e a 10 m do eixo → 0,5 + 1,2·10/tan 15° = 45,285 m (antes, 1,5 diagonal =
    30,075 m, que cortava o pé e o topo). Peça 20 × 1 × 1 numa vista com largura = metade da altura, a 45°: o meio
    comprimento de 10 m vale 20 m na altura → 0,5 + 1,2·20/tan 22,5° = 58,441 m, e na ortogonal 2·1,2·20 = 48 m."""
    cena = Cena3D()
    frente = Camera((0.0, 0.0, 0.0), (0.0, -1.0, 0.0), campo_visao=math.radians(30))
    cena.camera = frente
    cam = cena.enquadrar(caixa=(0, 0, 0, 1, 1, 20))
    assert cam.alvo == (0.5, 0.5, 10.0)
    assert cam.posicao == pytest.approx((0.5, 0.5 - 45.285, 10.0), abs=1e-3)
    cena.renderer.proporcao = lambda: 0.5
    cena.camera = Camera((0.0, 0.0, 0.0), (0.0, -1.0, 0.0))
    cam = cena.enquadrar(caixa=(0, 0, 0, 20, 1, 1))
    assert math.dist(cam.posicao, cam.alvo) == pytest.approx(58.441, abs=1e-3)
    assert cam.escala_ortogonal == pytest.approx(48.0)
    cena.camera = Camera((0.0, 0.0, 0.0), (0.0, 0.0, 1.0))           # de cima, com «cima» = z: não divide por zero
    assert math.isfinite(cena.enquadrar(caixa=(0, 0, 0, 20, 1, 1)).escala_ortogonal)


def test_diferenca_de_outro_edificio_e_recusada():
    e = _edificio()
    cena = Cena3D()
    cena.carregar(e)
    outro = _edificio()
    dif = cm.alterar(outro, outro.pavimentos[1].vigas[0].id, b=0.2)
    with pytest.raises(ValueError):
        cena.aplicar(dif)


def test_cena_sem_qt():
    import estructo.cena3d as m
    import estructo.geometria.solidos as s
    for modulo in (m, s):
        assert "PySide6" not in open(modulo.__file__, encoding="utf-8").read()
    e = _edificio()
    assert set(solidos_do_edificio(e)) == {e.pilares[0].id, e.pavimentos[1].vigas[0].id, e.pavimentos[0].lajes[0].id}


# --- modos e vistas padrão (I.3) -----------------------------------------------------------------
def _tres_pavimentos():
    pavs = [Pavimento(f"P{k}", 3.0 * k, 3.0, "Tipo") for k in range(4)]
    e = Edificio("M", "Residencial", pavimentos=[pavs[2], pavs[0], pavs[3], pavs[1]])   # fora de ordem de cota
    p = Pilar("P1", x=0.0, y=0.0, nasce_pavimento_id=pavs[0].id, morre_pavimento_id=pavs[3].id)
    el.converter_pilar_antigo(e, p)   # D-590: montado na convenção antiga
    sincronizar_lances(e, p)
    e.pilares.append(p)
    return e, pavs


def test_modos_isolado_vizinhos_e_edificio():
    e, (a, b, c, d) = _tres_pavimentos()
    r = RendererNulo()
    cena = Cena3D(r)
    cena.carregar(e)
    assert r.estados == {a.id: "normal", b.id: "normal", c.id: "normal", d.id: "normal"}
    cam = cena.camera
    assert cena.definir_modo("isolado", b.id) == {a.id: "oculto", b.id: "normal", c.id: "oculto", d.id: "oculto"}
    # vizinhos pela ordem de cota (não pela ordem da lista): b tem a embaixo e c em cima
    assert cena.definir_modo("vizinhos", b.id) == {a.id: "esmaecido", b.id: "normal", c.id: "esmaecido",
                                                   d.id: "oculto"}
    assert cena.definir_modo("vizinhos", d.id) == {a.id: "oculto", b.id: "oculto", c.id: "esmaecido",
                                                   d.id: "normal"}
    assert r.estados[d.id] == "normal" and cena.camera is cam          # trocar o modo não mexe na câmera
    assert set(cena.definir_modo("isolado", None).values()) == {"normal"}  # sem pavimento ativo: edifício
    assert set(cena.definir_modo("edificio", b.id).values()) == {"normal"}
    with pytest.raises(ValueError):
        cena.definir_modo("explodido")


def test_enquadrar_no_modo_isolado_so_ve_o_pavimento():
    e, (a, b, c, d) = _tres_pavimentos()
    cena = Cena3D()
    cena.carregar(e)
    cena.definir_modo("isolado", b.id)
    # pilar 20 × 20 (padrão do lance) em (0; 0); D-590: o lance de b é o que chega a ela, de 0 a 3 m: centro (0; 0; 1,5)
    assert cena.enquadrar().alvo == pytest.approx((0.0, 0.0, 1.5), **APROX)
    assert all(p.pavimento_id == b.id for p in cena.mostrados())


def test_vistas_padrao():
    e, _ = _tres_pavimentos()
    r = RendererNulo()
    cena = Cena3D(r)
    cena.carregar(e)
    cam = cena.vista_padrao("topo")
    # caixa do pilar inteiro: z de 0 a 9 m (D-590: o pilar chega à planta mais alta, em 9 m); câmera acima do alvo,
    # olhando para baixo, norte (+y) para cima
    assert cam.alvo[2] == pytest.approx(4.5, **APROX)
    assert cam.posicao[0] == pytest.approx(cam.alvo[0]) and cam.posicao[1] == pytest.approx(cam.alvo[1])
    assert cam.posicao[2] > cam.alvo[2] and cam.cima == (0.0, 1.0, 0.0) and cam.ortogonal
    frente = cena.vista_padrao("frente")
    assert frente.posicao[1] < frente.alvo[1] and frente.cima == (0.0, 0.0, 1.0) and frente.ortogonal
    iso = cena.vista_padrao("iso")
    d = [iso.posicao[i] - iso.alvo[i] for i in range(3)]
    assert d[0] > 0 and d[1] < 0 and d[2] > 0 and not iso.ortogonal
    assert d[0] == pytest.approx(-d[1]) and d[0] == pytest.approx(d[2])
    assert r.camera == iso


# --- I.4: ocultar, isolar, transparência, caixa de corte ------------------------------------------
def _cena():
    e = _edificio()
    r = RendererNulo()
    c = Cena3D(r)
    c.carregar(e)
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    return e, r, c, e.pilares[0].id, tipo.vigas[0].id, e.pavimentos[0].lajes[0].id


def test_ocultar_isolar_e_mostrar_tudo():
    e, r, c, pilar, viga, laje = _cena()
    c.selecionar([pilar, viga])
    assert c.ocultar([viga]) == {viga}
    assert r.escondidos == {viga}
    assert c.selecao == {pilar}                        # o que sai do desenho sai da seleção
    assert viga not in {p.elemento_id for p in c.mostrados()}
    # isolar a laje: o pilar também sai; a viga continua oculta
    assert c.isolar([laje]) == {viga, pilar}
    assert c.selecao == frozenset()
    assert {p.elemento_id for p in c.mostrados()} == {laje}
    # enquadrar só a laje: alvo no centro da caixa dela (planta 5 × 4)
    cam = c.enquadrar()
    x0, y0, z0, x1, y1, z1 = c.caixa(c.por_elemento[laje])
    assert cam.alvo == pytest.approx(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    assert (x0, y0, x1, y1) == pytest.approx((0.0, 0.0, 5.0, 4.0))
    c.isolar([])                                       # lista vazia não isola
    assert c.isolados is None and r.escondidos == {viga}
    c.mostrar_tudo()
    assert r.escondidos == frozenset() and len(c.mostrados()) == len(c.prismas())


def test_elemento_criado_durante_o_isolamento_fica_escondido_e_desfazer_volta_oculto():
    from estructo.modelo.comandos import Historico
    e, r, c, pilar, viga, laje = _cena()
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    c.ocultar([viga])
    from estructo.modelo import Obra, Projeto
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    dif = h.executar(cm.apagar(e, [viga]))
    c.aplicar(dif)
    assert viga not in c.por_elemento and r.escondidos == frozenset()
    h.desfazer()
    c.aplicar(dif)
    assert viga in c.por_elemento and r.escondidos == {viga}          # volta oculto
    c.isolar([pilar])
    nova = Viga("V9", b=0.14, h=0.4, pontos=[(0.0, 1.0), (4.0, 1.0)])
    c.aplicar(h.executar(cm.criar(e, nova, pavimento_id=tipo.id)))
    assert nova.id in r.escondidos


def test_transparencia_liga_e_desliga():
    e, r, c, pilar, viga, laje = _cena()
    assert c.definir_transparencia([laje]) == {laje}
    assert r.transparentes == {laje}
    c.definir_transparencia([laje], False)
    assert r.transparentes == frozenset()


def test_caixa_de_corte_seis_planos_e_filtro():
    from estructo.cena3d import CaixaCorte, planos_do_corte
    with pytest.raises(ValueError):
        CaixaCorte((0, 0, 0), (1, 0, 1))
    caixa = CaixaCorte((0.0, 0.0, 0.0), (2.0, 3.0, 4.0))
    planos = planos_do_corte(caixa)
    assert len(planos) == 6
    # ponto de dentro: distância ≥ 0 aos seis; ponto fora em x: negativo a um deles
    assert all(p.distancia((1.0, 1.0, 1.0)) >= 0 for p in planos)
    assert min(p.distancia((2.5, 1.0, 1.0)) for p in planos) == pytest.approx(-0.5)
    e, r, c, pilar, viga, laje = _cena()
    # caixa até z = 2,0: entram a laje do térreo (z −0,17 a −0,05, rebaixo 0,05 e espessura 0,12) e o 1º lance do
    # pilar (0 a 3); a viga do tipo pendura da cota 3,00 (topo 3,00 − dfs 0,10 = 2,90, fundo 2,90 − 0,50 = 2,40) e fica fora
    c.cortar(CaixaCorte((-10.0, -10.0, -1.0), (10.0, 10.0, 2.0)))
    assert r.corte == c.corte
    vis = c.visiveis()
    assert {p.elemento_id for p in vis} == {pilar, laje}
    assert [p.ocorrencia for p in vis if p.elemento_id == pilar] == [1]
    c.cortar(None)
    assert r.corte is None and len(c.visiveis()) == len(c.prismas())


def test_outro_edificio_zera_ocultar_isolar_e_apagar_o_isolado_desfaz_o_isolamento():
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.comandos import Historico
    e, r, c, pilar, viga, laje = _cena()
    c.isolar([viga])
    c.definir_transparencia([laje])
    c.selecionar([pilar])                                  # escondido pelo isolamento: não entra na seleção
    assert c.selecao == frozenset()
    c.carregar(e)                                          # o mesmo edifício remontado: o isolamento fica
    assert c.isolados == {viga}
    outro = _edificio()
    c.carregar(outro)
    assert c.isolados is None and c.transparentes == frozenset() and r.escondidos == frozenset()
    assert len(c.mostrados()) == len(c.prismas())
    # apagar o único isolado: o isolamento sai e a vista mostra o resto
    tipo = sorted(outro.pavimentos, key=lambda p: p.cota)[1]
    v = tipo.vigas[0].id
    c.isolar([v])
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[outro]))
    c.aplicar(h.executar(cm.apagar(outro, [v])))
    assert c.isolados is None and r.escondidos == frozenset() and c.mostrados()


def test_cor_por_elemento_liga_desliga_e_sai_com_outro_edificio():
    e, r, c, pilar, viga, laje = _cena()
    with pytest.raises(ValueError):
        c.definir_cor([viga], (1.2, 0.0, 0.0))
    c.definir_cor([viga, pilar], (1.0, 0.0, 0.0))
    assert r.cores == {viga: (1.0, 0.0, 0.0), pilar: (1.0, 0.0, 0.0)}
    c.definir_cor([pilar], None)
    assert r.cores == {viga: (1.0, 0.0, 0.0)}
    c.carregar(_edificio())
    assert c.cores == {} and r.cores == {}


def test_cor_de_elemento_apagado_volta_com_o_desfazer():
    """A cor definida com o elemento apagado chega ao renderer; quando o desfazer o recria, ele volta pintado."""
    from estructo.modelo import Obra, Projeto
    from estructo.modelo.comandos import Historico
    e, r, c, pilar, viga, laje = _cena()
    h = Historico(Projeto(obra=Obra("X", autores=["A"]), edificios=[e]))
    c.aplicar(h.executar(cm.apagar(e, [viga])))
    assert viga not in c.por_elemento
    c.definir_cor([viga], (0.0, 1.0, 0.0))
    assert r.cores == {viga: (0.0, 1.0, 0.0)}
    c.aplicar(h.desfazer())
    assert viga in c.por_elemento and r.cores == {viga: (0.0, 1.0, 0.0)}


def test_exibidos_recortados_seguem_iguais_ao_recorte_completo_apos_editar():
    """VIS-09: a edição refaz só o elemento e os vizinhos; o que o renderer tem é o recorte completo."""
    from estructo.geometria.encontros import recortar_encontros
    e = _edificio()
    r = RendererNulo()
    cena = Cena3D(r)
    cena.carregar(e)
    viga = e.pavimentos[1].vigas[0]
    for mudanca in ({"b": 0.30}, {"h": 0.80}, {"b": 0.12}):
        dif = cm.alterar(e, viga.id, **mudanca)
        cm.aplicar(e, dif)
        cena.aplicar(dif)
        completo = {p.id: p for lista in recortar_encontros(cena.prismas()).values() for p in lista}
        assert cena.exibidos == completo
        assert set(r.prismas) == set(completo)


# --- J.1q: corte da planta mostrado no 3D ---------------------------------------------------------------------
def test_regiao_do_corte_da_planta_planos_e_filtro():
    """Oráculo manual. Corte a = (0; 1) → b = (5; 1), profundidade 0,5: d = (1; 0), n à esquerda = (0; 1). Fica a
    faixa 0 ≤ x ≤ 5, 1 ≤ y ≤ 1,5, em toda a altura. Ponto (2; 1,2; 0): distâncias 0,2 (plano do corte), 2 (lateral
    por a), 3 (lateral por b), 0,3 (fundo). No edifício de `_edificio`: o pilar (y 1,8 a 2,2) e o 1º trecho da viga
    (y −0,07 a 0,07) ficam fora; o 2º trecho da viga (x = 4, y 0 a 3, duas ocorrências) e a laje (0..5 × 0..4)
    ficam. Com profundidade 1,0 (y até 2) o pilar entra."""
    from estructo.cena3d import RegiaoCorte, planos_do_corte, regiao_do_corte_da_planta
    from estructo.modelo import CortePlanta
    corte = CortePlanta("A", (0.0, 1.0), (5.0, 1.0), "completo", 0.5)
    reg = regiao_do_corte_da_planta(corte)
    assert isinstance(reg, RegiaoCorte) and reg.titulo == "A"
    assert reg.direcao == pytest.approx((0.0, 1.0, 0.0))
    planos = planos_do_corte(reg)
    assert [p.distancia((2.0, 1.2, 0.0)) for p in planos] == pytest.approx([0.2, 2.0, 3.0, 0.3])
    e = _edificio()
    cena = Cena3D()
    cena.carregar(e)
    pilar, viga, laje = e.pilares[0].id, e.pavimentos[1].vigas[0].id, e.pavimentos[0].lajes[0].id
    cena.cortar(reg)
    vis = cena.visiveis()
    assert {p.elemento_id for p in vis} == {viga, laje}
    assert sorted((p.ocorrencia, round(p.caixa[0], 2)) for p in vis if p.elemento_id == viga) == [(1, 3.93), (2, 3.93)]
    cena.cortar(regiao_do_corte_da_planta(CortePlanta("A", (0.0, 1.0), (5.0, 1.0), "completo", 1.0)))
    assert pilar in {p.elemento_id for p in cena.visiveis()}
    # corte local (sem profundidade): três planos, olha sem limite; ponto (2; 9; 0) dentro
    reg = regiao_do_corte_da_planta(CortePlanta("B", (0.0, 1.0), (5.0, 1.0), "local", 0.0))
    assert len(planos_do_corte(reg)) == 3 and min(p.distancia((2.0, 9.0, 0.0)) for p in planos_do_corte(reg)) > 0
    # sentido contrário (b → a): a profundidade vira para y negativo
    assert regiao_do_corte_da_planta(CortePlanta("C", (5.0, 1.0), (0.0, 1.0))).direcao == pytest.approx((0, -1, 0))
    with pytest.raises(ValueError):
        regiao_do_corte_da_planta(CortePlanta("D", (1.0, 1.0), (1.0, 1.0)))


def test_ver_corte_camera_ortogonal_de_frente_para_o_plano():
    """Oráculo manual. Mesmo corte (profundidade 0,5): o que fica dentro vai da laje do térreo (fundo −0,17 =
    −0,05 de rebaixo − 0,12) ao topo da viga na 2ª ocorrência do tipo (cota 3,00 + 2,88 = 5,88; topo 5,88 − dfs 0,10
    = 5,78). Alvo: meio de a → b (2,5; 1) mais metade da profundidade em n (y = 1,25), z = (−0,17 + 5,78)/2 = 2,805.
    Escala ortogonal = 1,05 × max(altura 5,95; comprimento 5) = 6,2475. Câmera atrás do plano (y < 1,25), na mesma
    cota do alvo, cima = Z."""
    from estructo.cena3d import regiao_do_corte_da_planta
    from estructo.modelo import CortePlanta
    corte = CortePlanta("A", (0.0, 1.0), (5.0, 1.0), "completo", 0.5)
    e = _edificio()
    cena = Cena3D()
    cena.carregar(e)
    cam = cena.ver_corte(regiao_do_corte_da_planta(corte), corte.a, corte.b, corte.profundidade)
    assert cam.ortogonal and cam.cima == (0.0, 0.0, 1.0)
    assert cam.alvo == pytest.approx((2.5, 1.25, 2.805))
    assert cam.escala_ortogonal == pytest.approx(6.2475)
    assert cam.posicao[0] == pytest.approx(2.5) and cam.posicao[2] == pytest.approx(2.805)
    assert cam.posicao[1] < 1.0
    assert cena.renderer.camera == cam and cena.corte.titulo == "A"


def test_focar_isola_o_elemento_com_os_vizinhos_transparentes():
    # «Ver em 3D» dos relatórios (Eng. Rodrigo, 28/11/2026): o pilar com as vigas que chegam nele, em transparência.
    # Oráculo geométrico: o pilar P1 (x 0,90..1,10; y 1,80..2,20 ou girado, z 0..8,76) e a viga V2 em y = 2,00 de
    # x 0 a 4 no Tipo (z 2,40..2,90) se cruzam; a V1 (em y = 0 e x = 4) fica a mais de 1,5 m do pilar; a laje do
    # térreo tem o topo em −0,05, 5 cm abaixo do pé do pilar (folga de 2 cm): não encosta.
    e, r, c, pilar, viga, laje = _cena()
    tipo = sorted(e.pavimentos, key=lambda p: p.cota)[1]
    v2 = Viga("V2", b=0.14, h=0.50, dfs=0.10, pontos=[(0.0, 2.0), (4.0, 2.0)])
    tipo.vigas.append(v2)
    c.carregar(e)
    assert c.vizinhos(pilar) == [v2.id]
    assert pilar in c.vizinhos(v2.id)
    assert c.focar(pilar) == [v2.id]
    assert {p.elemento_id for p in c.mostrados()} == {pilar, v2.id}
    assert r.transparentes == {v2.id} and c.opacidade(v2.id) == pytest.approx(0.35)
    assert c.selecao == {pilar}
    # focar outro desfaz a transparência anterior: a viga fica opaca e o pilar transparente
    c.focar(v2.id)
    assert pilar in r.transparentes and v2.id not in r.transparentes and c.selecao == {v2.id}
    assert c.vizinhos("nao-existe") == []
    # caixa de escopo («mais próximo dos nós», 28/11/2026): a caixa do elemento com 1 m em volta, e o foco recorta por ela.
    # Lance 1 do pilar (z 0 a 3,00): z de −1,00 a 4,00. Viga V2 no Tipo repetido 2×: só a 1ª ocorrência (fundo
    # 3,00 − 0,10 − 0,50 = 2,40; topo 2,90), z de 1,40 a 3,90; em x, de 0 − 0,07·0 − 1 = −1,00 a 4 + 1 = 5,00.
    mn, mx = c.caixa_de_escopo(pilar, faixa_z=(0.0, 3.0))
    assert (mn[2], mx[2]) == pytest.approx((-1.0, 4.0))
    mn, mx = c.caixa_de_escopo(v2.id)
    assert (mn[0], mx[0], mn[2], mx[2]) == pytest.approx((-1.0, 5.0, 1.40, 3.90))
    assert c.corte == CaixaCorte(mn, mx)
    c.focar(pilar, margem=None)
    assert c.corte is None
    # a laje que encosta (folga de 6 cm alcança o topo −0,05 da laje do térreo) entra nos vizinhos, mas não no foco
    assert laje in c.vizinhos(pilar, folga=0.06) and laje not in c.vizinhos(pilar, 0.06, excluir_tipos=("Laje",))
